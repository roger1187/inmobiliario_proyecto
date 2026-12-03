"""Pruebas de la preparación local y de la instantánea de demostración que se sube a git."""

import sqlite3

from scripts.setup_local import DEMO_DIR, render_env

EXAMPLE = (
    "# comentario\n"
    "APP_SECRET_KEY=cambia-esto   # firma las sesiones\n"
    "IMAGE_PROVIDER=gemini                    # gemini | fake\n"
    "GEMINI_API_KEY=\n"
)


def test_render_env_replaces_only_the_requested_variables() -> None:
    text = render_env(EXAMPLE, {"APP_SECRET_KEY": "abc", "IMAGE_PROVIDER": "fake"})

    assert text.splitlines() == [
        "# comentario",
        "APP_SECRET_KEY=abc",
        "IMAGE_PROVIDER=fake",
        "GEMINI_API_KEY=",
    ]


def test_the_demo_snapshot_has_no_people_data() -> None:
    connection = sqlite3.connect(DEMO_DIR / "portal-demo.db")
    try:
        counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("users", "user_sessions", "audit_log", "room_chat_messages")
        }
        ready = connection.execute(
            "SELECT COUNT(*) FROM room_renders WHERE status != 'ready' OR in_options = 0"
        ).fetchone()[0]
    finally:
        connection.close()

    assert counts == {"users": 0, "user_sessions": 0, "audit_log": 0, "room_chat_messages": 0}
    assert ready == 0
