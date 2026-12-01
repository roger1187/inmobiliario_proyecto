from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import AuditAction
from app.infrastructure.db.models import AuditLogModel
from tests.test_renders import rooms_of
from tests.test_typologies_api import CODE, post_typology

URL = f"/api/v1/typologies/{CODE}/visibility"


def render_ids(client: TestClient) -> list[int]:
    return [room["renders"][0]["id"] for room in rooms_of(client).values() if "renders" in room]


def visible_flags(client: TestClient) -> dict[int, bool]:
    return {
        render["id"]: render["visible"]
        for room in rooms_of(client).values()
        for render in room.get("renders", [])
    }


def change(client: TestClient, *items: tuple[int, bool]) -> Any:
    body = {"renders": [{"id": render_id, "visible": visible} for render_id, visible in items]}
    return client.put(URL, json=body)


def test_changing_the_visibility_needs_a_session(auth_client: TestClient) -> None:
    assert change(auth_client, (1, False)).status_code == 401


def test_every_option_is_visible_for_the_client_by_default(agent_client: TestClient) -> None:
    post_typology(agent_client)

    flags = visible_flags(agent_client)

    assert flags and all(flags.values())


def test_an_agent_hides_and_shows_options_and_the_catalog_reflects_it(
    agent_client: TestClient,
) -> None:
    post_typology(agent_client)
    first, second, *_ = render_ids(agent_client)

    response = change(agent_client, (first, False), (second, False))

    assert response.status_code == 200
    assert response.json() == {"shown": [], "hidden": sorted([first, second])}
    flags = visible_flags(agent_client)
    assert (flags[first], flags[second]) == (False, False)

    response = change(agent_client, (first, True))

    assert response.json() == {"shown": [first], "hidden": []}
    flags = visible_flags(agent_client)
    assert (flags[first], flags[second]) == (True, False)


def test_asking_for_what_is_already_set_changes_nothing(agent_client: TestClient) -> None:
    post_typology(agent_client)
    first = render_ids(agent_client)[0]

    response = change(agent_client, (first, True))

    assert response.json() == {"shown": [], "hidden": []}


def test_an_unknown_option_is_rejected_and_nothing_changes(agent_client: TestClient) -> None:
    post_typology(agent_client)
    first = render_ids(agent_client)[0]

    response = change(agent_client, (first, False), (999999, False))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "render_not_found"
    assert visible_flags(agent_client)[first] is True


def test_an_unknown_typology_is_not_found(agent_client: TestClient) -> None:
    post_typology(agent_client)
    first = render_ids(agent_client)[0]

    response = agent_client.put(
        "/api/v1/typologies/no-existe/visibility",
        json={"renders": [{"id": first, "visible": False}]},
    )

    assert response.status_code == 404


def test_an_empty_request_is_rejected(agent_client: TestClient) -> None:
    post_typology(agent_client)

    response = agent_client.put(URL, json={"renders": []})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_typology_input"


def test_the_change_is_recorded_in_the_audit_log_only_when_something_changed(
    agent_client: TestClient, db_session: Session
) -> None:
    post_typology(agent_client)
    first = render_ids(agent_client)[0]

    change(agent_client, (first, False))
    change(agent_client, (first, False))

    entry = db_session.scalars(
        select(AuditLogModel).where(
            AuditLogModel.action == AuditAction.RENDER_VISIBILITY_CHANGED.value
        )
    ).one()
    assert entry.entity_id == CODE
    assert entry.detail_json == {"shown": [], "hidden": [first]}
