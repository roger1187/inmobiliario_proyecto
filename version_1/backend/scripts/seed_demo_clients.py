"""Crea 10 clientes de PRUEBA con actividad, para probar el portal y las pantallas de analítica.

Uso (con el entorno virtual activo, desde ``version_1/backend``)::

    python -m scripts.seed_demo_clients --base-url http://192.168.1.20:8000

Los datos son inventados (DNI 700000NN, correos ``@prueba.test``, celulares 9000000NN) y no
corresponden a personas reales. Es repetible: los clientes que ya existen (mismo proyecto y DNI) se
dejan como están. Escribe los enlaces únicos en ``version_1/data/clientes-prueba.txt`` (carpeta
ignorada por git). Para borrarlos: ``--remove``.
"""

import argparse
import random
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import VERSION_DIR, get_settings
from app.domain.clients import new_access_token
from app.infrastructure.db.engine import create_db_engine
from app.infrastructure.db.models import (
    ClientContactModel,
    ClientFavoriteModel,
    ClientModel,
    ClientNoteModel,
    ClientRoomViewModel,
    ClientStageChangeModel,
    ClientTaskModel,
    ClientTypologyInterestModel,
    ClientTypologyViewModel,
    ClientVisitModel,
    PaletteModel,
    ProjectModel,
    RoomModel,
    SalesRoomVisitModel,
    TypologyModel,
    UserModel,
)

PROJECT_SLUG = "magna"
TEST_EMAIL_DOMAIN = "prueba.test"
OUTPUT_FILE = VERSION_DIR / "data" / "clientes-prueba.txt"
LINK_PREFIX = "#cliente-c-"
RANDOM_SEED = 7
STAGES = ("nuevo", "contactado", "interesado", "visita_agendada", "negociacion")
ROOM_SECONDS = (35, 150)
VISIT_MINUTES_DEFAULT = 5


@dataclass(frozen=True)
class Visit:
    """Un ingreso de prueba: hace cuántos días, hora, dispositivo y minutos que duró."""

    days_ago: int
    hour: int
    device: str = "mobile"
    minutes: int = VISIT_MINUTES_DEFAULT
    by_agent: bool = False


@dataclass(frozen=True)
class Contact:
    """Un contacto de prueba del asesor."""

    days_ago: int
    channel: str
    outcome: str
    summary: str


@dataclass(frozen=True)
class Spec:
    """Cómo es un cliente de prueba y qué hizo."""

    first_name: str
    last_name: str
    medium: str | None
    district: str
    age: str
    gender: str
    family: bool
    stage: str
    created_days_ago: int
    channel: str = "web"
    visits: tuple[Visit, ...] = ()
    typologies: tuple[str, ...] = ()
    interests: tuple[str, ...] = ()
    favorites: tuple[tuple[str, str], ...] = ()
    contacts: tuple[Contact, ...] = ()
    notes: tuple[str, ...] = ()
    sales_visit: tuple[int, str] | None = None
    tasks: tuple[tuple[str, int], ...] = field(default=())


FLAT_1, FLAT_3, DUPLEX = "flat-1-dormitorio", "flat-3-dormitorios", "duplex"
SPECS = (
    Spec(
        "Lucía",
        "Vargas",
        "referido",
        "San Miguel",
        "25-34",
        "F",
        False,
        "interesado",
        30,
        visits=(
            Visit(29, 19),
            Visit(14, 20, "desktop", 11),
            Visit(8, 21),
            Visit(2, 19),
            Visit(1, 20),
            Visit(0, 8),
        ),
        typologies=(FLAT_1,),
        interests=(FLAT_1,),
        favorites=(
            ("sala-comedor", "calida"),
            ("cocina", "suave"),
            ("dormitorio-principal", "calida"),
        ),
        contacts=(Contact(27, "whatsapp", "respondio", "Primer contacto; respondió en 2 h"),),
        notes=("Prefiere piso alto; consulta por financiamiento con crédito Mivivienda.",),
        tasks=(("Llamar a Lucía: proponer visita a la sala", 0),),
    ),
    Spec(
        "Jorge",
        "Salazar",
        "web",
        "Pueblo Libre",
        "35-44",
        "M",
        True,
        "contactado",
        24,
        visits=(
            Visit(23, 12),
            Visit(15, 19, "desktop", 9),
            Visit(9, 20),
            Visit(3, 19),
            Visit(1, 18),
        ),
        typologies=(FLAT_3, FLAT_1),
        interests=(FLAT_3,),
        contacts=(Contact(2, "llamada", "sin_respuesta", "No contestó"),),
        tasks=(("Enviar información del Flat 3 dormitorios", 0),),
    ),
    Spec(
        "Carmen",
        "Ríos",
        "visita",
        "Magdalena del Mar",
        "45-54",
        "F",
        True,
        "visita_agendada",
        21,
        channel="agent",
        visits=(
            Visit(21, 11, by_agent=True),
            Visit(20, 19),
            Visit(10, 20, "desktop", 12),
            Visit(4, 19),
            Visit(2, 21),
        ),
        typologies=(FLAT_1,),
        interests=(FLAT_1,),
        favorites=(("sala-comedor", "estandar"), ("bano", "suave")),
        contacts=(
            Contact(20, "presencial", "interesado", "Se registró en la sala de ventas"),
            Contact(5, "whatsapp", "interesado", "Confirma que irá"),
        ),
        notes=("Viene con su esposo; quiere ver la vista del piso 8.",),
        sales_visit=(-3, "agendada"),
    ),
    Spec(
        "Diego",
        "Campos",
        "redes",
        "Jesús María",
        "25-34",
        "M",
        False,
        "nuevo",
        6,
        visits=(Visit(5, 22), Visit(3, 23), Visit(1, 22)),
        typologies=(DUPLEX,),
        tasks=(("Primer contacto con Diego", -2),),
    ),
    Spec(
        "Rosa",
        "Huamán",
        "redes",
        "Cercado de Lima",
        "35-44",
        "F",
        True,
        "contactado",
        18,
        visits=(Visit(17, 13), Visit(6, 19)),
        typologies=(FLAT_3,),
        interests=(FLAT_3,),
        contacts=(Contact(15, "whatsapp", "respondio", "Pidió precios"),),
        tasks=(("Retomar a Rosa con una novedad", 3),),
    ),
    Spec(
        "Miguel",
        "Torres",
        "web",
        "Breña",
        "25-34",
        "M",
        False,
        "nuevo",
        9,
        visits=(Visit(8, 20), Visit(5, 19, "desktop")),
        typologies=(FLAT_1,),
    ),
    Spec(
        "Ana",
        "Flores",
        "redes",
        "San Borja",
        "18-24",
        "F",
        False,
        "contactado",
        25,
        visits=(Visit(12, 15),),
        typologies=(FLAT_1,),
        contacts=(
            Contact(22, "whatsapp", "sin_respuesta", "Sin respuesta"),
            Contact(10, "llamada", "no_interesado", "Dijo que por ahora no"),
        ),
    ),
    Spec(
        "Luis",
        "Mendoza",
        None,
        "Los Olivos",
        "25-34",
        "M",
        False,
        "nuevo",
        4,
        tasks=(("Primer contacto con Luis", -1),),
    ),
    Spec(
        "Paola",
        "Quispe",
        "visita",
        "San Miguel",
        "35-44",
        "F",
        True,
        "interesado",
        7,
        channel="agent",
        visits=(Visit(7, 11, "desktop", 20, by_agent=True), Visit(6, 20), Visit(2, 21)),
        typologies=(FLAT_1,),
        interests=(FLAT_1,),
        favorites=(("sala-comedor", "calida"),),
        contacts=(Contact(7, "presencial", "interesado", "Se registró en la sala de ventas"),),
    ),
    Spec(
        "Sergio",
        "Ramos",
        "referido",
        "Surquillo",
        "35-44",
        "M",
        True,
        "negociacion",
        28,
        visits=(
            Visit(27, 18),
            Visit(20, 19, "desktop", 14),
            Visit(12, 20),
            Visit(6, 19),
            Visit(2, 19),
        ),
        typologies=(FLAT_1, FLAT_3),
        interests=(FLAT_1,),
        favorites=(
            ("sala-comedor", "estandar"),
            ("cocina", "estandar"),
            ("dormitorio-principal", "suave"),
        ),
        contacts=(
            Contact(26, "whatsapp", "respondio", "Llegó por referido"),
            Contact(11, "llamada", "interesado", "Quiere visitar"),
            Contact(4, "whatsapp", "interesado", "Pide propuesta"),
        ),
        notes=("Asistió a la sala; evalúa el 101 y el 201.", "Pidió condiciones de pago."),
        sales_visit=(-9, "asistio"),
    ),
)


def _at(days_ago: float, hour: int = 12) -> datetime:
    """Fecha y hora UTC: hace ``days_ago`` días a la hora indicada."""
    base = datetime.now(UTC) - timedelta(days=days_ago)
    return base.replace(hour=hour, minute=random.randint(0, 59), second=0, microsecond=0)


def _dni(index: int) -> str:
    return f"700000{index:02d}"


def _create_client(
    db: Session, spec: Spec, index: int, project_id: int, agents: list[int]
) -> ClientModel:
    """Guarda un cliente de prueba con toda su actividad."""
    created = _at(spec.created_days_ago, 10)
    agent_id = agents[index % len(agents)]
    client = ClientModel(
        project_id=project_id,
        assigned_user_id=agent_id,
        dni=_dni(index + 1),
        first_name=spec.first_name,
        last_name=spec.last_name,
        email=f"cliente{index + 1:02d}@{TEST_EMAIL_DOMAIN}",
        phone=f"9000000{index + 1:02d}",
        access_token=new_access_token(),
        consent_accepted=True,
        consent_at=created,
        consent_text_version="prueba",
        registration_channel=spec.channel,
        acquisition_medium=spec.medium,
        district=spec.district,
        age_range=spec.age,
        gender=spec.gender,
        has_family=spec.family,
        stage=spec.stage,
        last_activity_at=created,
        created_at=created,
        updated_at=created,
    )
    db.add(client)
    db.flush()
    _add_visits(db, client, spec)
    _add_interest(db, client, spec)
    _add_follow_up(db, client, spec, agent_id, created)
    return client


def _add_visits(db: Session, client: ClientModel, spec: Spec) -> None:
    """Ingresos, tipologías y ambientes vistos."""
    typologies = {t.code: t.id for t in db.scalars(select(TypologyModel))}
    rooms = {r.code: r for r in db.scalars(select(RoomModel))}
    last = client.created_at
    first_own: datetime | None = None
    for position, visit in enumerate(sorted(spec.visits, key=lambda v: -v.days_ago)):
        start = _at(visit.days_ago, visit.hour)
        row = ClientVisitModel(
            client_id=client.id,
            started_at=start,
            ended_at=start + timedelta(minutes=visit.minutes),
            device_type=visit.device,
            is_first=position == 0 and not visit.by_agent,
            agent_user_id=client.assigned_user_id if visit.by_agent else None,
        )
        db.add(row)
        db.flush()
        last = max(last, start)
        if not visit.by_agent:
            first_own = first_own or start
            for code in spec.typologies[: 1 + position % 2]:
                db.add(
                    ClientTypologyViewModel(
                        client_id=client.id,
                        visit_id=row.id,
                        typology_id=typologies[code],
                        viewed_at=start,
                        seconds_spent=random.randint(*ROOM_SECONDS),
                    )
                )
                if code == "flat-1-dormitorio":
                    for room in rooms.values():
                        if room.typology_id == typologies[code] and room.kind:
                            db.add(
                                ClientRoomViewModel(
                                    visit_id=row.id,
                                    client_id=client.id,
                                    room_id=room.id,
                                    seconds_spent=random.randint(*ROOM_SECONDS),
                                    viewed_at=start,
                                )
                            )
    client.first_visit_at = first_own
    client.last_activity_at = last


def _add_interest(db: Session, client: ClientModel, spec: Spec) -> None:
    """Interés marcado y favoritas."""
    typologies = {t.code: t.id for t in db.scalars(select(TypologyModel))}
    rooms = {r.code: r for r in db.scalars(select(RoomModel))}
    palettes = {p.code: p.id for p in db.scalars(select(PaletteModel))}
    for code in spec.interests:
        db.add(
            ClientTypologyInterestModel(
                client_id=client.id, typology_id=typologies[code], marked_at=_at(2, 20)
            )
        )
    for room_code, palette_code in spec.favorites:
        room = rooms[room_code]
        db.add(
            ClientFavoriteModel(
                client_id=client.id,
                typology_id=room.typology_id,
                room_id=room.id,
                palette_id=palettes[palette_code],
                created_at=_at(2, 20),
            )
        )


def _add_follow_up(
    db: Session, client: ClientModel, spec: Spec, agent_id: int, created: datetime
) -> None:
    """Contactos, notas, etapas, visita a la sala y tareas."""
    for contact in spec.contacts:
        when = _at(contact.days_ago, 11)
        db.add(
            ClientContactModel(
                client_id=client.id,
                user_id=agent_id,
                channel=contact.channel,
                direction="saliente",
                outcome=contact.outcome,
                summary=contact.summary,
                contacted_at=when,
            )
        )
        client.last_contacted_at = max(client.last_contacted_at or when, when)
    for text in spec.notes:
        db.add(
            ClientNoteModel(client_id=client.id, user_id=agent_id, body=text, created_at=_at(3, 10))
        )
    path = STAGES[: STAGES.index(spec.stage) + 1]
    previous: str | None = None
    for step, stage in enumerate(path):
        when = created + (datetime.now(UTC) - created) * (step / len(path))
        db.add(
            ClientStageChangeModel(
                client_id=client.id,
                user_id=None if previous is None else agent_id,
                from_stage=previous,
                to_stage=stage,
                suggested_by_system=previous is None,
                changed_at=when,
            )
        )
        previous = stage
    if spec.sales_visit:
        days, status = spec.sales_visit
        db.add(
            SalesRoomVisitModel(
                client_id=client.id, user_id=agent_id, scheduled_at=_at(days, 11), status=status
            )
        )
    for title, days in spec.tasks:
        db.add(
            ClientTaskModel(
                client_id=client.id,
                assigned_user_id=agent_id,
                title=title,
                due_at=_at(-days, 9),
                origin="manual",
            )
        )


def _write_links(links: list[tuple[str, str, str]], base_url: str) -> None:
    lines = [f"Clientes de PRUEBA (datos inventados). Base: {base_url}", ""]
    lines += [
        f"{name} · DNI {dni}\n  {base_url}/{LINK_PREFIX}{token}" for name, dni, token in links
    ]
    OUTPUT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def remove_demo_clients(db: Session) -> int:
    """Borra los clientes de prueba (por el dominio de su correo) y toda su actividad."""
    ids = list(
        db.scalars(select(ClientModel.id).where(ClientModel.email.like(f"%@{TEST_EMAIL_DOMAIN}")))
    )
    db.execute(delete(ClientModel).where(ClientModel.id.in_(ids)))
    return len(ids)


def main(argv: list[str] | None = None) -> int:
    """Crea (o borra, con ``--remove``) los clientes de prueba.

    Returns:
        0 si terminó bien; 1 si no encuentra el proyecto o no hay asesores.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        help="dirección con la que se abre el portal (en el celular: la IP de esta computadora)",
    )
    parser.add_argument("--remove", action="store_true", help="borra los clientes de prueba")
    args = parser.parse_args(argv)
    random.seed(RANDOM_SEED)
    engine = create_db_engine(get_settings().database_url)
    with sessionmaker(engine, expire_on_commit=False)() as db:
        if args.remove:
            print(f"Clientes de prueba borrados: {remove_demo_clients(db)}")
            db.commit()
            return 0
        project = db.scalar(select(ProjectModel).where(ProjectModel.slug == PROJECT_SLUG))
        agents = list(
            db.scalars(select(UserModel.id).where(UserModel.is_active).order_by(UserModel.id))
        )
        if project is None or not agents:
            print("Falta el proyecto o un usuario activo: corre antes el seed.", file=sys.stderr)
            return 1
        links: list[tuple[str, str, str]] = []
        for index, spec in enumerate(SPECS):
            existing = db.scalar(
                select(ClientModel).where(
                    ClientModel.project_id == project.id, ClientModel.dni == _dni(index + 1)
                )
            )
            client = existing or _create_client(db, spec, index, project.id, agents)
            links.append(
                (f"{client.first_name} {client.last_name}", client.dni, client.access_token)
            )
        db.commit()
    _write_links(links, args.base_url.rstrip("/"))
    print(f"{len(links)} clientes de prueba listos. Enlaces en: {OUTPUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
