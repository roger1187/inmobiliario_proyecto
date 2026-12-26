"""Interfaces de los repositorios que necesitan los servicios."""

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Protocol

from app.domain.administration import AgencyUpdate, ProjectUpdate
from app.domain.catalog import Agency, Catalog, Plan, Project, Typology
from app.domain.chat import ChatMessage, ChatRender, DraftJob, Interpretation, RoomContext
from app.domain.clients import ClientData, ClientRecord
from app.domain.enums import RoleCode
from app.domain.follow_up import (
    ContactEntry,
    FollowUp,
    NewContact,
    NoteEntry,
    Overview,
    RoomVisitEntry,
    StageEntry,
    TaskEntry,
)
from app.domain.renders import (
    GeneratedImage,
    PlanReferences,
    RenderJob,
    RenderReview,
    ReviewSummary,
)
from app.domain.scenes import RoomBrief, RoomLayout, RoomScene, SceneRoom
from app.domain.units import TypologyInfo, UnitRow, UnitsOverview
from app.domain.users import ActiveSession, AuditEntry, Credentials, NewUser, User, UserChanges


class CatalogRepository(Protocol):
    """Lectura del catálogo almacenado."""

    def get_catalog(self) -> Catalog | None:
        """Devuelve el catálogo del proyecto.

        Returns:
            El catálogo, o ``None`` si aún no se ha cargado.
        """
        ...


class TypologyRepository(Protocol):
    """Escritura de tipologías en el proyecto."""

    def add(self, typology: Typology) -> None:
        """Agrega una tipología, con sus plantas y ambientes, al final del proyecto.

        Args:
            typology: tipología nueva.

        Raises:
            CatalogNotSeeded: si todavía no hay un proyecto cargado.
            TypologyAlreadyExists: si ya existe una con el mismo código.
        """
        ...


class PlanStore(Protocol):
    """Convierte el plano de una tipología (PDF, JPG o PNG) en imágenes y las guarda."""

    def save_plan(self, code: str, content: bytes) -> tuple[Plan, ...]:
        """Convierte el plano en la planta de uno o más niveles y la guarda.

        Args:
            code: código de la tipología, para nombrar los archivos.
            content: contenido del archivo: un PDF (cada página es un nivel) o una imagen.

        Returns:
            Una planta por página, en orden de nivel.

        Raises:
            InvalidTypologyInput: si el archivo no es un PDF ni una imagen legible, o está en
                blanco.
        """
        ...

    def discard(self, plans: tuple[Plan, ...]) -> None:
        """Borra las imágenes de unas plantas (por si la tipología no llegó a guardarse).

        Args:
            plans: plantas cuyas imágenes se borran.
        """
        ...


class RenderRepository(Protocol):
    """Almacenamiento de las imágenes realistas de los ambientes."""

    def queue_missing(self, typology_code: str | None, name: str) -> list[int]:
        """Deja pendiente el render de cada ambiente preparado que aún no tiene uno listo.

        Solo considera los ambientes visualizables con la escena validada. Crea el render de
        los que no tienen ninguno y vuelve a poner como pendientes los que fallaron. No toca
        los listos ni los que ya están pendientes.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.
            name: nombre de la opción que se crea (por ejemplo, «Referencial»).

        Returns:
            Los identificadores de los renders que quedaron pendientes por esta llamada.
        """
        ...

    def queue_base(self, room_id: int, name: str) -> int:
        """Deja pendiente la imagen referencial de un ambiente, la tenga o no.

        Si el ambiente no tiene opciones, crea la referencial. Si ya la tiene (su primera
        opción), la vuelve a poner como pendiente y marca las demás opciones como basadas en
        la versión anterior.

        Args:
            room_id: identificador del ambiente.
            name: nombre de la opción si hay que crearla (por ejemplo, «Referencial»).

        Returns:
            El identificador del render que quedó pendiente.

        Raises:
            RenderRequestInProgress: si la referencial ya se está generando.
        """
        ...

    def pending_ids(self, typology_code: str | None) -> list[int]:
        """Devuelve los renders pendientes, en el orden de los ambientes.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.

        Returns:
            Los identificadores de los renders pendientes.
        """
        ...

    def get_job(self, render_id: int) -> RenderJob | None:
        """Reúne lo necesario para generar un render.

        Args:
            render_id: identificador del render.

        Returns:
            El trabajo, o ``None`` si el render no existe.
        """
        ...

    def mark_ready(
        self,
        render_id: int,
        image_path: str,
        prompt: str,
        model: str,
        *,
        review: RenderReview | None = None,
        attempts: int = 1,
    ) -> None:
        """Marca un render como listo y guarda con qué prompt y modelo se generó.

        Args:
            render_id: identificador del render.
            image_path: ruta pública de la imagen guardada.
            prompt: texto enviado al generador.
            model: nombre del modelo que generó la imagen.
            review: revisión de la imagen guardada; ``None`` si no se revisó.
            attempts: cuántas imágenes se generaron para elegir la guardada.
        """
        ...

    def base_reviews(self, typology_code: str) -> dict[str, ReviewSummary]:
        """Devuelve la revisión de la imagen referencial lista de cada ambiente.

        Args:
            typology_code: código de la tipología.

        Returns:
            La revisión por código de ambiente; los ambientes sin revisión no aparecen.
        """
        ...

    def mark_failed(self, render_id: int, error: str) -> None:
        """Marca un render como fallido.

        Args:
            render_id: identificador del render.
            error: motivo, en español.
        """
        ...

    def count_images_since(self, since: datetime) -> int:
        """Cuenta las imágenes generadas desde un momento (para el tope diario).

        Incluye los intentos descartados por la revisión de los renders listos.

        Args:
            since: inicio del período (UTC).

        Returns:
            Cuántas imágenes se generaron en ese período.
        """
        ...


class ImageGenerator(Protocol):
    """Genera una imagen realista a partir de un texto y de imágenes de referencia."""

    model_name: str

    def generate(self, prompt: str, references: Sequence[bytes]) -> GeneratedImage:
        """Genera la imagen.

        Args:
            prompt: descripción de lo que se quiere ver.
            references: imágenes de referencia en PNG, en el orden en que las nombra el
                prompt (por ejemplo, la planta marcada y la ampliación con la cámara).

        Returns:
            La imagen generada.

        Raises:
            ImageGenerationError: si el proveedor falla o no devuelve una imagen.
        """
        ...


class RenderReviewer(Protocol):
    """Revisa una imagen generada contra el plano y la ficha del ambiente."""

    def review(
        self, prompt: str, references: PlanReferences, image: GeneratedImage
    ) -> RenderReview:
        """Revisa la imagen.

        Args:
            prompt: instrucciones con los datos del ambiente, su ficha y su orientación.
            references: planta marcada y ampliación con la cámara.
            image: imagen generada que se revisa.

        Returns:
            La revisión, con su puntaje y las contradicciones encontradas.

        Raises:
            RenderReviewFailed: si Claude falla, declina el pedido o no devuelve una revisión.
        """
        ...


class RenderFiles(Protocol):
    """Lectura de las plantas y escritura de las imágenes generadas."""

    def plan_references(self, plan: Plan, scene: RoomScene) -> PlanReferences:
        """Dibuja sobre la planta el contorno del ambiente y la cámara de su escena.

        Args:
            plan: planta con su imagen y su recorte.
            scene: escena del ambiente (contorno y cámara normalizados sobre el recorte).

        Returns:
            La planta marcada y la ampliación con la cámara, en PNG.

        Raises:
            OSError: si no se puede leer la imagen de la planta.
        """
        ...

    def read_render(self, image_path: str) -> bytes:
        """Lee una imagen realista ya generada, como PNG, para usarla de referencia.

        Args:
            image_path: ruta pública de la imagen (``media/renders/...``).

        Returns:
            Los bytes del PNG.

        Raises:
            OSError: si la ruta no es de una imagen generada o no se puede leer.
        """
        ...

    def save_render(self, stem: str, image: GeneratedImage) -> str:
        """Guarda una imagen generada.

        Args:
            stem: nombre del archivo, sin extensión.
            image: imagen a guardar.

        Returns:
            La ruta pública con la que se sirve la imagen.

        Raises:
            ImageGenerationError: si el tipo de imagen no es compatible.
            OSError: si no se puede escribir el archivo.
        """
        ...


class ChatRepository(Protocol):
    """Almacenamiento del chat del asistente de cada ambiente."""

    def get_room_context(self, typology_code: str, room_code: str) -> RoomContext | None:
        """Reúne los datos de un ambiente visualizable.

        Args:
            typology_code: código de la tipología.
            room_code: código del ambiente.

        Returns:
            El contexto, o ``None`` si el ambiente no existe o no tiene tipo.
        """
        ...

    def history(self, room_id: int, limit: int) -> list[ChatMessage]:
        """Devuelve los últimos mensajes del chat de un ambiente, del más antiguo al más nuevo.

        Args:
            room_id: ambiente.
            limit: cuántos mensajes como máximo.

        Returns:
            Los mensajes, con su imagen si la tienen.
        """
        ...

    def has_pending(self, room_id: int) -> bool:
        """Indica si hay una imagen del chat generándose en el ambiente.

        Args:
            room_id: ambiente.

        Returns:
            ``True`` si hay un borrador pendiente.
        """
        ...

    def add_request(self, room_id: int, user_id: int, text: str) -> int:
        """Guarda el pedido del agente y deja pendiente la respuesta del asistente.

        Args:
            room_id: ambiente.
            user_id: agente que escribe.
            text: lo que pidió.

        Returns:
            El identificador del render borrador que se debe generar.
        """
        ...

    def get_draft_job(self, render_id: int) -> DraftJob | None:
        """Reúne lo necesario para generar un borrador del chat.

        Args:
            render_id: identificador del render borrador.

        Returns:
            El trabajo, o ``None`` si no existe o no es un borrador.
        """
        ...

    def other_names(self, room_id: int, render_id: int) -> list[str]:
        """Devuelve los nombres de las demás imágenes listas de un ambiente.

        Args:
            room_id: ambiente.
            render_id: imagen que se excluye (la que se está nombrando).

        Returns:
            Los nombres de las otras imágenes listas.
        """
        ...

    def complete(
        self, render_id: int, title: str, reply: str, image_path: str, prompt: str, model: str
    ) -> None:
        """Deja listo un borrador y completa la respuesta del asistente.

        Args:
            render_id: identificador del render borrador.
            title: nombre de la opción.
            reply: respuesta del asistente al agente.
            image_path: ruta pública de la imagen guardada.
            prompt: texto enviado al generador.
            model: modelo que generó la imagen.
        """
        ...

    def fail(self, render_id: int, reply: str, error: str) -> None:
        """Marca un borrador como fallido y completa la respuesta del asistente.

        Args:
            render_id: identificador del render borrador.
            reply: respuesta del asistente al agente.
            error: motivo, en español.
        """
        ...

    def add_alternative(self, render_id: int) -> ChatRender:
        """Agrega un borrador listo como alternativa (opción de diseño) del ambiente.

        Args:
            render_id: identificador del render borrador.

        Returns:
            La imagen ya agregada.

        Raises:
            RenderNotFound: si la imagen no existe.
            RenderNotAddable: si ya estaba agregada o no está lista.
        """
        ...


class RequestInterpreter(Protocol):
    """Convierte el pedido del agente en instrucciones visuales para el generador de imágenes."""

    def interpret(self, request: str, context: RoomContext) -> Interpretation:
        """Interpreta y enriquece el pedido.

        Args:
            request: lo que escribió el agente.
            context: datos del ambiente.

        Returns:
            Título, instrucciones visuales y respuesta para el agente. No falla: si no puede
            interpretar, usa el texto del agente tal cual.
        """
        ...


class UserRepository(Protocol):
    """Almacenamiento de usuarios."""

    def add(self, new_user: NewUser) -> User:
        """Guarda un usuario nuevo.

        Args:
            new_user: datos del usuario, con la clave ya en hash.

        Returns:
            El usuario guardado, con su identificador.

        Raises:
            RoleNotFound: si el rol no existe.
            AgencyNotFound: si la inmobiliaria no existe.
            ProjectNotFound: si el proyecto asociado no existe en esa inmobiliaria.
            UsernameAlreadyTaken: si el nombre de usuario ya existe.
            DniAlreadyRegistered: si el DNI ya está registrado.
        """
        ...

    def list_for_agency(self, agency_slug: str) -> list[User]:
        """Lista los usuarios de una inmobiliaria, ordenados por nombre.

        Args:
            agency_slug: identificador de la inmobiliaria.

        Returns:
            Sus usuarios, activos o no.
        """
        ...

    def get(self, user_id: int) -> User | None:
        """Busca un usuario por su identificador.

        Args:
            user_id: identificador del usuario.

        Returns:
            El usuario, o ``None`` si no existe.
        """
        ...

    def find_admin(self, agency_slug: str) -> User | None:
        """Busca al administrador de una inmobiliaria (activo o no).

        Args:
            agency_slug: identificador de la inmobiliaria.

        Returns:
            El administrador, o ``None`` si todavía no tiene.
        """
        ...

    def update(self, user_id: int, changes: UserChanges) -> User:
        """Reemplaza los datos editables de un usuario.

        Args:
            user_id: usuario a editar.
            changes: datos nuevos, ya validados.

        Returns:
            El usuario actualizado.

        Raises:
            UserNotFound: si el usuario no existe.
            ProjectNotFound: si el proyecto asociado no existe en su inmobiliaria.
            RoleNotFound: si el rol de administrador no existe.
            DniAlreadyRegistered: si el DNI ya lo tiene otro usuario.
        """
        ...

    def get_credentials(self, username: str) -> Credentials | None:
        """Busca un usuario activo por su nombre, con el hash de su clave.

        Args:
            username: nombre de usuario ya normalizado.

        Returns:
            El usuario y su hash, o ``None`` si no existe o está desactivado.
        """
        ...

    def mark_login(self, user_id: int, at: datetime) -> None:
        """Guarda la fecha del último inicio de sesión.

        Args:
            user_id: usuario que inició sesión.
            at: momento del inicio de sesión (UTC).
        """
        ...

    def set_password(self, user_id: int, password_hash: str) -> None:
        """Reemplaza la clave de un usuario.

        Args:
            user_id: usuario al que se le cambia la clave.
            password_hash: hash de la clave nueva.
        """
        ...

    def grant_role(self, username: str, role: RoleCode) -> User:
        """Agrega un rol a un usuario (si ya lo tiene, no cambia nada).

        Args:
            username: nombre de usuario ya normalizado.
            role: rol que se agrega.

        Returns:
            El usuario con sus roles actualizados.

        Raises:
            UserNotFound: si el usuario no existe.
            RoleNotFound: si el rol no existe.
        """
        ...


class SessionRepository(Protocol):
    """Almacenamiento de sesiones de usuario (solo se guarda el hash del token)."""

    def add(
        self,
        user_id: int,
        token_hash: str,
        expires_at: datetime,
        ip_masked: str | None,
        user_agent: str | None,
    ) -> int:
        """Crea una sesión.

        Args:
            user_id: dueño de la sesión.
            token_hash: hash del token de la cookie.
            expires_at: vencimiento por inactividad (UTC).
            ip_masked: IP con el último tramo oculto.
            user_agent: navegador, recortado.

        Returns:
            El identificador de la sesión.
        """
        ...

    def get_active(self, token_hash: str, now: datetime, idle: timedelta) -> ActiveSession | None:
        """Busca una sesión vigente, marca su última actividad y la renueva.

        Args:
            token_hash: hash del token de la cookie.
            now: momento actual (UTC).
            idle: tiempo sin actividad que tolera la sesión; el vencimiento pasa a ser
                ``now + idle``.

        Returns:
            La sesión si existe, no venció, no fue revocada y su usuario sigue activo.
        """
        ...

    def revoke(self, session_id: int, at: datetime) -> None:
        """Revoca una sesión.

        Args:
            session_id: sesión a revocar.
            at: momento de la revocación (UTC).
        """
        ...


class AuditLogRepository(Protocol):
    """Almacenamiento de la bitácora (solo se agregan entradas)."""

    def add(self, entry: AuditEntry) -> None:
        """Agrega una entrada a la bitácora.

        Args:
            entry: la entrada a guardar.
        """
        ...


class ProjectRepository(Protocol):
    """Lectura y edición de los proyectos de una inmobiliaria."""

    def list_for_agency(self, agency_slug: str) -> list[Project]:
        """Devuelve los proyectos de una inmobiliaria.

        Args:
            agency_slug: identificador de la inmobiliaria.

        Returns:
            Los proyectos, en orden de creación.
        """
        ...

    def get(self, agency_slug: str, slug: str) -> Project | None:
        """Busca un proyecto de una inmobiliaria.

        Args:
            agency_slug: identificador de la inmobiliaria.
            slug: identificador del proyecto.

        Returns:
            El proyecto, o ``None`` si no existe en esa inmobiliaria.
        """
        ...

    def update(self, agency_slug: str, slug: str, update: ProjectUpdate) -> Project:
        """Reemplaza los datos editables de un proyecto.

        Args:
            agency_slug: identificador de la inmobiliaria.
            slug: identificador del proyecto.
            update: datos nuevos, ya validados.

        Returns:
            El proyecto actualizado.

        Raises:
            ProjectNotFound: si el proyecto no existe en esa inmobiliaria.
        """
        ...


class AgencyRepository(Protocol):
    """Lectura y edición de una inmobiliaria y su marca."""

    def get(self, slug: str) -> Agency | None:
        """Busca una inmobiliaria.

        Args:
            slug: identificador de la inmobiliaria.

        Returns:
            La inmobiliaria, o ``None`` si no existe.
        """
        ...

    def update(self, slug: str, update: AgencyUpdate) -> Agency:
        """Reemplaza los datos editables de la inmobiliaria.

        Args:
            slug: identificador de la inmobiliaria.
            update: datos nuevos, ya validados.

        Returns:
            La inmobiliaria actualizada.

        Raises:
            AgencyNotFound: si la inmobiliaria no existe.
        """
        ...

    def set_logo(self, slug: str, logo_path: str | None) -> Agency:
        """Guarda la ruta pública del logo (o la borra con ``None``).

        Args:
            slug: identificador de la inmobiliaria.
            logo_path: ruta pública del logo, o ``None`` para quitarlo.

        Returns:
            La inmobiliaria actualizada.

        Raises:
            AgencyNotFound: si la inmobiliaria no existe.
        """
        ...


class LogoStore(Protocol):
    """Almacén de los archivos de logo."""

    def save(self, agency_slug: str, content: bytes, extension: str) -> str:
        """Guarda la imagen del logo con un nombre único.

        Args:
            agency_slug: inmobiliaria dueña del logo, para nombrar el archivo.
            content: bytes de la imagen, ya validada.
            extension: extensión del archivo, sin punto (``png``, ``jpg`` o ``webp``).

        Returns:
            La ruta pública del archivo (relativa a la raíz del sitio).
        """
        ...

    def discard(self, logo_path: str) -> None:
        """Borra un archivo de logo guardado antes (si ya no existe, no hace nada).

        Args:
            logo_path: ruta pública devuelta por :meth:`save`.
        """
        ...


class RenderVisibilityRepository(Protocol):
    """Almacena qué opciones de diseño puede ver el cliente."""

    def set_visible(
        self, typology_code: str, changes: Mapping[int, bool]
    ) -> tuple[list[int], list[int]]:
        """Cambia la visibilidad de varias opciones de una tipología.

        Args:
            typology_code: tipología a la que pertenecen las opciones.
            changes: nueva visibilidad por identificador de imagen.

        Returns:
            Los identificadores que pasaron a visibles y los que pasaron a ocultos; no incluye
            las opciones que ya estaban como se pidió.

        Raises:
            RenderNotFound: si alguna imagen no es una opción lista de esa tipología.
        """
        ...


class RoomSceneRepository(Protocol):
    """Almacena la escena (contorno, cámara y ficha) de cada ambiente."""

    def find_room(self, typology_code: str, room_code: str) -> SceneRoom | None:
        """Busca un ambiente visualizable.

        Args:
            typology_code: código de la tipología.
            room_code: código del ambiente.

        Returns:
            El ambiente con su planta, o ``None`` si no existe o no tiene tipo.
        """
        ...

    def list_rooms(self, typology_code: str) -> dict[str, SceneRoom]:
        """Devuelve los ambientes visualizables de una tipología.

        Args:
            typology_code: código de la tipología.

        Returns:
            Los ambientes con tipo, por código de ambiente y en el orden del CSV.
        """
        ...

    def list_for_typology(self, typology_code: str) -> dict[str, RoomScene]:
        """Devuelve las escenas de los ambientes de una tipología.

        Args:
            typology_code: código de la tipología.

        Returns:
            La escena de cada ambiente que la tiene, por código de ambiente.
        """
        ...

    def save(self, room_id: int, scene: RoomScene, validated_by: int | None) -> None:
        """Crea o reemplaza la escena de un ambiente.

        Args:
            room_id: identificador del ambiente.
            scene: escena nueva.
            validated_by: usuario que la validó; ``None`` si queda como borrador.
        """
        ...


class BriefProposer(Protocol):
    """Propone la ficha de un ambiente a partir de su planta marcada (lo hace Claude)."""

    def propose(self, prompt: str, images: Sequence[bytes]) -> RoomBrief:
        """Pide la ficha del ambiente.

        Args:
            prompt: instrucciones con los datos del ambiente y la dirección de la cámara.
            images: imágenes PNG de la planta marcada, en el orden que describe el prompt.

        Returns:
            La ficha propuesta.

        Raises:
            BriefProposalUnavailable: si no hay clave de Anthropic configurada.
            BriefProposalFailed: si Claude falla o no devuelve una ficha utilizable.
        """
        ...


class LayoutProposer(Protocol):
    """Ubica los ambientes sobre la planta y elige la cámara de cada uno (lo hace Claude)."""

    def propose(self, prompt: str, images: Sequence[bytes]) -> dict[str, RoomLayout]:
        """Pide el contorno y la cámara de cada ambiente.

        Args:
            prompt: instrucciones con los ambientes de la tipología y sus medidas.
            images: la planta con su cuadrícula de coordenadas, en PNG.

        Returns:
            El contorno y la cámara de cada ambiente, por código de ambiente.

        Raises:
            LayoutProposalFailed: si Claude falla o no devuelve una respuesta utilizable.
        """
        ...


class UnitRepository(Protocol):
    """Lectura y reemplazo de los departamentos de un proyecto."""

    def overview(self, project_slug: str) -> UnitsOverview:
        """Devuelve los departamentos y las tipologías de un proyecto.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Sus departamentos (por piso y código) y todas sus tipologías, con o sin plano.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...

    def typologies(self, project_slug: str) -> list[TypologyInfo]:
        """Lista las tipologías de un proyecto, con o sin departamentos y con o sin plano.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Sus tipologías, en el orden en que se muestran.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...

    def replace(self, project_slug: str, rows: Sequence[UnitRow]) -> UnitsOverview:
        """Reemplaza todos los departamentos del proyecto por los de ``rows``.

        Las tipologías que no existen se crean (solo con nombre, área y niveles, pendientes de
        plano); las que existen se reutilizan sin tocar su plano ni sus ambientes. Todo ocurre
        en la misma transacción.

        Args:
            project_slug: identificador del proyecto.
            rows: filas ya validadas.

        Returns:
            Los departamentos y tipologías resultantes.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...


class ClientRepository(Protocol):
    """Lectura y escritura de los clientes de un proyecto y de lo que hacen en el portal."""

    def list_for_project(self, project_slug: str) -> list[ClientRecord]:
        """Lista los clientes de un proyecto, del más reciente al más antiguo.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Los clientes con su actividad.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...

    def find_by_dni(self, project_slug: str, dni: str) -> ClientRecord | None:
        """Busca un cliente por su DNI dentro de un proyecto.

        Args:
            project_slug: identificador del proyecto.
            dni: DNI de 8 dígitos.

        Returns:
            El cliente, o ``None`` si no está registrado.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...

    def find_by_token(self, project_slug: str, token: str) -> ClientRecord | None:
        """Busca un cliente por el código de su enlace único.

        Args:
            project_slug: identificador del proyecto.
            token: código del enlace.

        Returns:
            El cliente, o ``None`` si el código no corresponde a ninguno.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...

    def create(
        self,
        project_slug: str,
        data: ClientData,
        token: str,
        channel: str,
        assigned_user_id: int | None,
    ) -> ClientRecord:
        """Guarda un cliente nuevo.

        Args:
            project_slug: identificador del proyecto.
            data: datos del cliente.
            token: código de su enlace único.
            channel: ``web`` si se registró solo o ``agent`` si lo registró un asesor.
            assigned_user_id: asesor que lo atiende, si lo registró uno.

        Returns:
            El cliente guardado.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...

    def update(self, client_id: int, data: ClientData) -> ClientRecord:
        """Corrige los datos de un cliente.

        Args:
            client_id: identificador del cliente.
            data: datos corregidos.

        Returns:
            El cliente actualizado.

        Raises:
            ClientNotFound: si el cliente no existe.
        """
        ...

    def add_visit(self, client_id: int, device: str | None, agent_user_id: int | None) -> None:
        """Registra un ingreso al portal con el enlace del cliente.

        Args:
            client_id: identificador del cliente.
            device: ``mobile``, ``desktop`` o ``tablet``, si se conoce.
            agent_user_id: asesor que entró «como el cliente»; ``None`` si fue el cliente.

        Raises:
            ClientNotFound: si el cliente no existe.
        """
        ...

    def add_typology_view(self, client_id: int, typology_code: str) -> None:
        """Registra que el cliente recorrió una tipología.

        Args:
            client_id: identificador del cliente.
            typology_code: código de la tipología.

        Raises:
            ClientNotFound: si el cliente no existe.
            InvalidClientInput: si la tipología no es del proyecto del cliente.
        """
        ...

    def set_interest(
        self, client_id: int, typology_code: str, marked: bool, agent_user_id: int | None
    ) -> None:
        """Marca o quita el interés del cliente en una tipología.

        Args:
            client_id: identificador del cliente.
            typology_code: código de la tipología.
            marked: ``True`` para marcar, ``False`` para quitar.
            agent_user_id: asesor que lo hizo «como el cliente», o ``None``.

        Raises:
            ClientNotFound: si el cliente no existe.
            InvalidClientInput: si la tipología no es del proyecto del cliente.
        """
        ...

    def set_favorite(
        self,
        client_id: int,
        typology_code: str,
        room_code: str,
        option: str | None,
        agent_user_id: int | None,
    ) -> None:
        """Guarda o quita la favorita del cliente para un ambiente.

        Args:
            client_id: identificador del cliente.
            typology_code: código de la tipología.
            room_code: código del ambiente.
            option: ``r:<id de la imagen>`` o ``p:<código de la paleta>``; ``None`` la quita.
            agent_user_id: asesor que lo hizo «como el cliente», o ``None``.

        Raises:
            ClientNotFound: si el cliente no existe.
            InvalidClientInput: si el ambiente o la opción no existen.
        """
        ...


class FollowUpRepository(Protocol):
    """Lectura y escritura del seguimiento de un cliente (contactos, notas y etapas)."""

    def get(self, project_slug: str, client_id: int) -> FollowUp:
        """Devuelve el seguimiento de un cliente.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.

        Returns:
            Contactos, notas y cambios de etapa, del más reciente al más antiguo.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        ...

    def add_note(self, project_slug: str, client_id: int, user_id: int, body: str) -> NoteEntry:
        """Agrega una nota del asesor.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que escribe la nota.
            body: texto de la nota.

        Returns:
            La nota guardada.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        ...

    def add_contact(
        self,
        project_slug: str,
        client_id: int,
        user_id: int,
        contact: NewContact,
    ) -> ContactEntry:
        """Registra un contacto del asesor con el cliente.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que contactó al cliente.
            contact: canal, dirección, resultado y resumen.

        Returns:
            El contacto guardado.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        ...

    def change_stage(
        self, project_slug: str, client_id: int, user_id: int, stage: str, reason: str | None
    ) -> StageEntry:
        """Cambia la etapa del cliente y deja el registro del cambio.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que mueve al cliente.
            stage: etapa nueva.
            reason: motivo, si lo hay.

        Returns:
            El cambio guardado.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        ...

    def overview(self, project_slug: str) -> Overview:
        """Resume el seguimiento de todos los clientes del proyecto.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Contactos y notas por cliente, tareas pendientes y visitas a la sala.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        ...

    def add_task(
        self, project_slug: str, client_id: int, user_id: int, title: str, due_at: datetime
    ) -> TaskEntry:
        """Crea una tarea pendiente.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor responsable.
            title: qué hay que hacer.
            due_at: para cuándo.

        Returns:
            La tarea guardada.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        ...

    def complete_task(self, project_slug: str, task_id: int) -> TaskEntry:
        """Marca una tarea como hecha.

        Args:
            project_slug: identificador del proyecto.
            task_id: identificador de la tarea.

        Returns:
            La tarea hecha.

        Raises:
            TaskNotFound: si la tarea no existe en el proyecto.
        """
        ...

    def add_room_visit(
        self, project_slug: str, client_id: int, user_id: int, scheduled_at: datetime
    ) -> RoomVisitEntry:
        """Agenda una visita a la sala de ventas.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que atiende.
            scheduled_at: fecha y hora de la visita.

        Returns:
            La visita guardada.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        ...

    def set_room_visit_status(
        self, project_slug: str, visit_id: int, status: str
    ) -> RoomVisitEntry:
        """Cambia el estado de una visita a la sala.

        Args:
            project_slug: identificador del proyecto.
            visit_id: identificador de la visita.
            status: estado nuevo.

        Returns:
            La visita actualizada.

        Raises:
            TaskNotFound: si la visita no existe en el proyecto.
        """
        ...
