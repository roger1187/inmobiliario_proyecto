# Despliegues del portal desde VS Code con Claude Code

Guía para que los despliegues a Google Cloud se hagan desde VS Code con la extensión de Claude Code, sin entrar a la consola web. Describe la instalación hecha el 3 de diciembre de 2026.

---

## 0. Qué decirle a Claude Code (mensajes para copiar y pegar)

Guarda primero este archivo en el repositorio como `version_1/deploy/DESPLIEGUE_GCP_CLAUDE_CODE.md`. Después usa estos mensajes en el chat de Claude Code, en VS Code.

### 0.1 Configuración inicial (una sola vez)

Antes de pegar este mensaje, completa tú la sección 4 de este documento (instalar gcloud e iniciar sesión).

```text
Lee version_1/deploy/DESPLIEGUE_GCP_CLAUDE_CODE.md completo. Luego:
1. Crea .claude/skills/desplegar/SKILL.md con el contenido exacto de la sección 5.
2. Crea o completa .claude/settings.json con las reglas de la sección 6, sin borrar las que ya existan.
3. Agrega al final de CLAUDE.md la sección «Despliegue» de la sección 7.
4. Comprueba que tengo acceso a producción, sin cambiar nada:
   - gcloud config list (proyecto portal-inmobiliario-516615)
   - gcloud compute instances list (portal-vm en RUNNING)
   - gcloud compute ssh portal-vm --zone us-central1-a --command "systemctl is-active portal && git -C /home/portal/app rev-parse --short HEAD"
5. Muéstrame el diff de los archivos que creaste y el resultado de cada comprobación.
No hagas commit ni push: yo lo reviso primero. No leas ningún .env.
```

### 0.2 Sincronizar: ver si producción está al día

```text
Sincroniza y dime el estado, sin desplegar:
1. git fetch origin y dime si mi rama local está adelante o atrás de origin/dev_roger, y si tengo cambios sin commit.
2. Dime qué commit corre en la VM:
   gcloud compute ssh portal-vm --zone us-central1-a --command "sudo -u portal git -C /home/portal/app log -1 --oneline"
3. Lista los commits de origin/dev_roger que todavía no están en la VM, y marca los que tengan migraciones (alembic), variables nuevas (.env.example) o dependencias nuevas (pyproject.toml).
4. Revisa que el portal responda: curl -s https://34-29-77-181.nip.io/api/v1/health
```

En este proyecto, «sincronizar» tiene tres tramos:

1. **Tu PC → GitHub:** `git push` a `dev_roger`. Claude Code siempre te pedirá confirmación.
2. **GitHub → VM:** `/desplegar`.
3. **Producción → tu PC:** solo para mirar el estado, con el mensaje anterior. **Nunca** se copian a tu PC la base de datos ni el `.env` de producción.

### 0.3 Publicar

```text
/desplegar <motivo del cambio>
```

Antes de escribirlo, revisa la sección 8 («Antes de publicar»). La skill comprueba buena parte de esa lista, pero no toda.

---

## 1. Qué hay hoy en producción

| Dato | Valor |
|---|---|
| Portal | https://34-29-77-181.nip.io |
| Cuenta de Google | proyectoinmobiliario20261@gmail.com |
| Proyecto GCP | `portal-inmobiliario-516615` |
| VM | `portal-vm` · e2-medium (2 vCPU, 4 GB) · Ubuntu 24.04 · zona `us-central1-a` |
| IP estática | `34.29.77.181` (nombre `portal-ip`) |
| Bucket de respaldos | `gs://portal-inmobiliario-respaldos-rc2612` (us-central1) |
| Código en la VM | `/home/portal/app` (clon de `roger1187/inmobiliario_proyecto`, rama `dev_roger`) |
| Servicio | `portal.service` (systemd, uvicorn en `127.0.0.1:8000`) |
| HTTPS | Caddy (`/etc/caddy/Caddyfile`), certificado de Let's Encrypt automático |
| Configuración | `/home/portal/app/version_1/.env`, solo en la VM, permisos 600. **Nunca va al repositorio** |
| Respaldo diario | `/usr/local/bin/respaldo-portal.sh`, todos los días a las 03:00 UTC (22:00 en Lima), vía `/etc/cron.d/respaldo-portal` |
| Cambio de clave de usuarios | `/home/portal/reset_clave.py` (está fuera del repositorio; ver sección 10) |

**Cómo funciona un despliegue:** el código va de tu PC a GitHub con `git push` a `dev_roger`. Después se corre en la VM `deploy/actualizar.sh`, que hace seis pasos:

1. Respalda la base.
2. Hace `git pull --ff-only`.
3. Instala las dependencias.
4. Corre las migraciones (`alembic upgrade head`).
5. Reinicia el servicio.
6. Comprueba `/api/v1/health`.

Desplegar desde VS Code consiste en que Claude Code dispare ese script por SSH con la CLI de Google Cloud.

---

## 2. Qué necesitas además de este MD

| # | Qué | ¿Obligatorio? | Para qué |
|---|---|---|---|
| 1 | **Google Cloud CLI** (`gcloud`) en tu PC | Sí | Conectarse por SSH a la VM y consultar el proyecto |
| 2 | **Iniciar sesión en gcloud con tu cuenta** (`gcloud auth login`) | Sí | Identificarte ante GCP. No hace falta ninguna clave descargada |
| 3 | **Git** con permiso de *push* a `dev_roger` | Sí | Subir los cambios que luego baja la VM |
| 4 | **Extensión de Claude Code** en VS Code | Sí | Hacer el trabajo |
| 5 | **Skill `/desplegar`** en el repositorio (sección 5) | Muy recomendable | Que el despliegue siga siempre los mismos pasos y verificaciones |
| 6 | **Permisos de Claude Code** (`.claude/settings.json`, sección 6) | Muy recomendable | Permitir solo los comandos de despliegue y bloquear los peligrosos |
| 7 | **Sección «Despliegue» en `CLAUDE.md`** (sección 7) | Recomendable | Que Claude Code conozca la VM, las rutas y las reglas |
| 8 | **Cuenta de servicio** | **No, por ahora** | Ver la sección 3 |
| 9 | **Deploy key de GitHub en la VM** | Solo si el repositorio pasa a ser privado | Que la VM pueda hacer `git pull` |

---

## 3. ¿Hace falta una cuenta de servicio?

**Hoy no.** Desde tu PC, lo más simple y seguro es usar **tu propia cuenta** con `gcloud auth login`. Esa cuenta es dueña del proyecto y puede conectarse por SSH. Una cuenta de servicio no agrega nada mientras despliegues solo tú, desde tu máquina.

**Nunca descargues una clave JSON de cuenta de servicio.** Es el error más común. Una clave JSON da acceso permanente al proyecto: si se filtra (por un commit, un chat o una captura), cualquiera puede usarla, y el repositorio hoy es público.

**Cuándo sí conviene una cuenta de servicio:**

- **Nivel 2: limitar lo que puede hacer Claude Code.** Creas una cuenta `desplegador` con permisos mínimos y gcloud la **suplanta** (*impersonation*), sin claves descargadas. Así, aunque Claude Code se equivoque, no puede borrar la VM ni tocar la facturación. Los pasos están en el anexo A.
- **Nivel 3: despliegue automático al hacer push** (GitHub Actions). Se usa **Workload Identity Federation**, también sin claves. Conviene más adelante, cuando haya pruebas automáticas que corran antes de desplegar.

---

## 4. Preparar tu PC (una sola vez)

### 4.1 Instalar la Google Cloud CLI

- **Windows:** descarga el instalador desde la documentación oficial («Install the gcloud CLI»). Durante la instalación, deja marcada la opción de agregar `gcloud` al PATH.
- Cierra y vuelve a abrir VS Code, y luego comprueba en su terminal:

```powershell
gcloud --version
```

### 4.2 Iniciar sesión y fijar el proyecto

```powershell
gcloud auth login                     # se abre el navegador: entra con proyectoinmobiliario20261@gmail.com
gcloud config set project portal-inmobiliario-516615
gcloud config set compute/zone us-central1-a
gcloud compute instances list         # debe mostrar portal-vm en RUNNING
```

> `gcloud auth login` lo haces **tú**. Claude Code no debe escribir contraseñas ni códigos de verificación.

### 4.3 Probar el SSH sin consola web

```powershell
gcloud compute ssh portal-vm --command "systemctl is-active portal && curl -s http://127.0.0.1:8000/api/v1/health"
```

La primera vez, gcloud crea una llave SSH en tu PC y la registra en el proyecto.

- **En Windows,** gcloud usa PuTTY (`plink`). La primera vez puede aparecer una ventana que pregunta si confías en la llave del servidor: acéptala tú.
- **Resultado esperado:** `active` y `{"status":"ok",...}`.

---

## 5. Skill `/desplegar` para Claude Code

Crea este archivo en el repositorio: **`.claude/skills/desplegar/SKILL.md`**

```markdown
---
name: desplegar
description: Despliega la rama dev_roger del portal inmobiliario en la VM portal-vm de Google Cloud y verifica que quedó funcionando.
disable-model-invocation: true
argument-hint: "[motivo del despliegue]"
allowed-tools: Bash(git status *) Bash(git log *) Bash(git fetch *) Bash(git rev-parse *) Bash(gcloud compute ssh *) Bash(curl *)
---

Despliega el portal en producción. Motivo: $ARGUMENTS

Datos fijos: proyecto `portal-inmobiliario-516615`, VM `portal-vm`, zona `us-central1-a`,
rama `dev_roger`, URL https://34-29-77-181.nip.io

1. **Antes de desplegar**
   - `git status`: si hay cambios sin commit, detente y pregúntame.
   - `git fetch origin` y comprueba que `HEAD` es igual a `origin/dev_roger`. Si falta hacer push, detente y pregúntame. No hagas push sin mi confirmación.
   - En `version_1/backend`, corre `ruff`, `mypy` y `pytest`. Si algo falla, detente y muéstrame el error.
   - Dime en una línea qué commits se van a desplegar (`git log --oneline` del rango nuevo).

2. **Desplegar**
   ```
   gcloud compute ssh portal-vm --zone us-central1-a --project portal-inmobiliario-516615 --command "sudo bash /home/portal/app/version_1/deploy/actualizar.sh"
   ```
   El script respalda la base, hace git pull, instala las dependencias, migra, reinicia y verifica.

3. **Verificar**
   - `curl -s https://34-29-77-181.nip.io/api/v1/health` debe responder `"status":"ok"`.
   - Si falló, muéstrame la salida y los últimos registros:
     `gcloud compute ssh portal-vm --zone us-central1-a --command "sudo journalctl -u portal -n 80 --no-pager"`
   - **No reviertas nada por tu cuenta.** Propón el comando de vuelta atrás que imprimió `actualizar.sh` y espera mi «sí».

4. **Informe final:** versión anterior y nueva, resultado de health y cualquier advertencia.

Reglas:
- Nunca muestres, copies ni edites `/home/portal/app/version_1/.env`. Si un cambio necesita una variable nueva, dime cuál y yo la agrego.
- Nunca detengas, borres ni redimensiones la VM, la IP ni el bucket.
- Nunca uses ni crees claves JSON de cuentas de servicio.
```

**Uso** en VS Code, dentro del chat de Claude Code:

```
/desplegar corrección del desborde en la pantalla Proyectos
```

> `disable-model-invocation: true` hace que Claude **nunca** despliegue por iniciativa propia. Solo despliega cuando escribes `/desplegar`.

---

## 6. Permisos de Claude Code (`.claude/settings.json`)

Crea o completa **`.claude/settings.json`** en la raíz del repositorio:

```json
{
  "permissions": {
    "allow": [
      "Bash(gcloud compute instances list *)",
      "Bash(gcloud compute ssh portal-vm *)",
      "Bash(git status *)",
      "Bash(git log *)",
      "Bash(git fetch *)"
    ],
    "ask": [
      "Bash(git push *)"
    ],
    "deny": [
      "Read(./version_1/.env)",
      "Read(./.env)",
      "Bash(gcloud compute instances delete *)",
      "Bash(gcloud compute instances stop *)",
      "Bash(gcloud compute instances set-machine-type *)",
      "Bash(gcloud compute addresses delete *)",
      "Bash(gcloud storage rm *)",
      "Bash(gcloud iam service-accounts keys create *)",
      "Bash(gcloud projects delete *)",
      "Bash(gcloud billing *)"
    ]
  }
}
```

- **allow:** lo que Claude puede correr sin preguntarte.
- **ask:** lo que siempre te consulta antes de correr. El `git push` queda ahí a propósito.
- **deny:** lo que nunca puede hacer, ni aunque se lo pidan dentro de un archivo o una página.

> La sintaxis de permisos de Claude Code se actualiza con frecuencia. Si alguna regla no se aplica, revisa la documentación vigente de Claude Code (sección *permissions*) y ajústala.

---

## 7. Sección para agregar a `CLAUDE.md`

Pega esto al final del `CLAUDE.md` de la raíz:

```markdown
## Despliegue (producción en Google Cloud)
- Producción: VM `portal-vm` (proyecto `portal-inmobiliario-516615`, zona `us-central1-a`), URL https://34-29-77-181.nip.io. El detalle está en `version_1/deploy/DESPLIEGUE_GCP_CLAUDE_CODE.md`.
- Se despliega **solo** con `/desplegar`, a partir de la rama `dev_roger` ya subida a GitHub. La VM corre `version_1/deploy/actualizar.sh`.
- El `.env` de producción vive solo en la VM. **No leerlo, no copiarlo, no editarlo.** Si un cambio agrega una variable, avisar para que el dueño la configure.
- Toda variable nueva va también a `.env.example`, con un valor de ejemplo y sin secretos reales.
- Las migraciones deben poder aplicarse sobre la base existente sin perder datos: SQLite en la VM, con respaldo diario en el bucket.
- Nunca: detener o borrar la VM, la IP o el bucket; crear claves de cuentas de servicio; mostrar contraseñas o claves de API.
```

---

## 8. Antes de publicar (consideraciones)

`actualizar.sh` solo hace: respaldo de la base, `git pull`, dependencias de Python, migraciones, reinicio y verificación. **Todo lo demás corre por tu cuenta.** Revisa esta lista antes de cada `/desplegar`.

### 8.1 Código y rama

- [ ] **La VM sigue la rama `dev_roger`.** Lo que no esté subido a `origin/dev_roger` no se despliega.
- [ ] **Nada de `git push --force` a `dev_roger`.** La VM hace `git pull --ff-only`: si reescribes el historial, el despliegue falla.
- [ ] **No edites código directamente en la VM.** Un cambio local bloquea el `git pull`. Todo cambio pasa por el repositorio.
- [ ] **`ruff`, `mypy` y `pytest`** pasan en `version_1/backend`.
- [ ] **Probaste a mano los flujos del README (sección 4)** en escritorio y a **~375 px** de ancho, sin desbordes horizontales.

### 8.2 Base de datos

- [ ] **Si hay una migración nueva, debe funcionar sobre la base con datos**, no solo sobre una vacía. Evita borrar o renombrar columnas en el mismo paso en que dejas de usarlas.
- [ ] **El respaldo previo es automático.** `actualizar.sh` guarda `data/respaldos/antes-de-actualizar-<fecha>.db`, y además está el respaldo nocturno en el bucket.
- [ ] **No pruebes con datos de producción en tu PC.** Para probar una migración, usa los datos de demostración (`scripts.setup_local`).

### 8.3 Configuración (`.env`)

- [ ] **Si el cambio agrega una variable**, agrégala a `.env.example` con un valor de ejemplo, **y agrégala tú en el `.env` de la VM antes de desplegar.** Si no, la app puede no arrancar.
- [ ] **Ninguna clave, contraseña ni token en el código ni en los commits.** El repositorio es **público**.
- [ ] **Si cambias de modelo de IA** (`GEMINI_IMAGE_MODEL`, `ANTHROPIC_MODEL`), verifica antes que el modelo exista en la API.

### 8.4 Cosas que `actualizar.sh` no hace (manuales, por SSH)

- [ ] **Paquetes del sistema nuevos** (`apt-get install …`).
- [ ] **Cambios en el servicio** (`/etc/systemd/system/portal.service`, y luego `sudo systemctl daemon-reload`).
- [ ] **Cambios en HTTPS o en el dominio** (`/etc/caddy/Caddyfile`, y luego `sudo systemctl reload caddy`).
- [ ] **Cambios en el respaldo** (`/usr/local/bin/respaldo-portal.sh` o el cron).
- [ ] **Datos nuevos** que no vienen en una migración, por ejemplo imágenes o renders iniciales.

### 8.5 Momento y comunicación

- [ ] **El reinicio corta el portal unos segundos.** No publiques durante una demostración con clientes.
- [ ] **Los usuarios con el portal abierto pueden ver la versión anterior** por la caché del navegador. Avísales que recarguen con `Ctrl+F5`.

### 8.6 Después de publicar

- [ ] **Verifica:** `health` en `ok`, inicio de sesión y la pantalla Visualizar, en escritorio y en celular.
- [ ] **Revisa los errores de los primeros minutos:** `sudo journalctl -u portal -n 100 --no-pager`.
- [ ] **Si algo falló, vuelve atrás.** `actualizar.sh` imprime el `git checkout <commit anterior>` y el `restaurar.sh <respaldo>`. Ejecútalos tú, o Claude Code con tu «sí».

### 8.7 Costos

- [ ] **Generación con Gemini:** cada imagen nueva cuesta. El tope diario es `IMAGE_DAILY_BUDGET_USD` en el `.env`.
- [ ] **Tipo de máquina:** cambiarlo cambia el costo. Hoy es e2-medium, unos USD 24.46 al mes mientras dure el crédito de prueba. Eso no se cambia desde `/desplegar`.

---

## 9. Operación diaria desde VS Code

Pídeselo a Claude Code en lenguaje normal, o corre tú mismo estos comandos en la terminal de VS Code:

| Tarea | Comando |
|---|---|
| Desplegar | `/desplegar <motivo>` |
| Ver si está vivo | `curl -s https://34-29-77-181.nip.io/api/v1/health` |
| Ver registros | `gcloud compute ssh portal-vm --command "sudo journalctl -u portal -n 100 --no-pager"` |
| Reiniciar la app | `gcloud compute ssh portal-vm --command "sudo systemctl restart portal"` |
| Respaldo manual | `gcloud compute ssh portal-vm --command "sudo /usr/local/bin/respaldo-portal.sh"` |
| Ver respaldos | `gcloud storage ls gs://portal-inmobiliario-respaldos-rc2612/db/` |
| Restaurar la base | `gcloud compute ssh portal-vm --command "sudo bash /home/portal/app/version_1/deploy/restaurar.sh gs://portal-inmobiliario-respaldos-rc2612/db/portal-AAAA-MM-DD.db"` |
| Terminal interactiva | `gcloud compute ssh portal-vm` |

**Lo que haces tú en la terminal interactiva, no Claude Code:**

- Editar el `.env`: `sudo -u portal nano /home/portal/app/version_1/.env` y luego `sudo systemctl restart portal`.
- Crear un usuario: `sudo -u portal bash -c 'cd /home/portal/app/version_1/backend && INITIAL_AGENT_USERNAME=NUEVO INITIAL_AGENT_PASSWORD= .venv/bin/python -m scripts.create_agent'`. Si además debe ser administrador, agrega al final: `&& .venv/bin/python -m scripts.grant_role NUEVO admin`.
- Cambiar una clave: `sudo -u portal bash -c 'cd /home/portal/app/version_1/backend && .venv/bin/python /home/portal/reset_clave.py USUARIO'`.

---

## 10. Pendientes recomendados

1. **Pasar `reset_clave.py` al repositorio** como `version_1/backend/scripts/reset_password.py`, con docstrings, tipos y pruebas, según los estándares de `CLAUDE.md`. Hoy solo existe en la VM, en `/home/portal/reset_clave.py`.
2. **Desborde horizontal en Proyectos con ancho de celular:** a 360 px, la tarjeta del proyecto (`.pj-card-head`, `.pj-facts`) mide 511 px. Planos y Visualizar se ven bien.
3. **Repositorio privado:** hoy es público. Si pasa a privado, la VM necesita una *deploy key* de solo lectura para hacer `git pull` (anexo B).
4. **Dominio propio** en lugar de `nip.io`: un registro A a `34.29.77.181`, más cambiar `PUBLIC_BASE_URL` y `CORS_ORIGINS` en el `.env` y el nombre en `/etc/caddy/Caddyfile`.
5. **Fin de la prueba gratuita (alrededor del 3 de marzo de 2027):** decidir entre bajar `portal-vm` a e2-micro (gratis salvo la IP) o pasar la cuenta a pago. Hay un recordatorio programado para el 24 de febrero de 2027.
6. **Cambiar las claves** que se compartieron durante la instalación antes de usar datos reales.

---

## Anexo A: cuenta de servicio `desplegador` con suplantación (opcional, nivel 2)

Ejecuta estos comandos **tú**, en la terminal de VS Code. Necesitan tu cuenta de dueño.

```powershell
$P = "portal-inmobiliario-516615"
$SA = "desplegador@$P.iam.gserviceaccount.com"
$VM_SA = "595830350136-compute@developer.gserviceaccount.com"

gcloud iam service-accounts create desplegador --display-name "Despliegue del portal" --project $P

# Permisos mínimos: ver instancias y entrar por SSH con sudo (OS Login)
gcloud projects add-iam-policy-binding $P --member "serviceAccount:$SA" --role roles/compute.viewer
gcloud projects add-iam-policy-binding $P --member "serviceAccount:$SA" --role roles/compute.osAdminLogin
gcloud iam service-accounts add-iam-policy-binding $VM_SA --member "serviceAccount:$SA" --role roles/iam.serviceAccountUser --project $P

# Tu cuenta puede suplantarla (sin claves JSON)
gcloud iam service-accounts add-iam-policy-binding $SA --member "user:proyectoinmobiliario20261@gmail.com" --role roles/iam.serviceAccountTokenCreator --project $P

# Activar OS Login en la VM
gcloud compute instances add-metadata portal-vm --zone us-central1-a --metadata enable-oslogin=TRUE
```

Desde ese momento, los comandos de despliegue llevan `--impersonate-service-account $SA`, por ejemplo:

```powershell
gcloud compute ssh portal-vm --zone us-central1-a --impersonate-service-account $SA --command "sudo bash /home/portal/app/version_1/deploy/actualizar.sh"
```

Ajusta la skill `/desplegar` para que use esa opción.

**Antes de activarlo, ten en cuenta:**

- **OS Login cambia cómo se entra por SSH.** Las llaves guardadas en los metadatos dejan de funcionar y se usan permisos de IAM. El botón SSH de la consola web sigue funcionando para tu cuenta de dueño.
- **Prueba primero.** Haz el cambio en un momento tranquilo, prueba que `gcloud compute ssh` funcione con suplantación, y si algo falla vuelve atrás con `--metadata enable-oslogin=FALSE`.
- **Revisa los roles.** Comprueba que sigan vigentes en la documentación oficial de Compute Engine (*OS Login* y *service account impersonation*).

---

## Anexo B: deploy key si el repositorio pasa a ser privado

En la VM, como usuario `portal`:

```bash
sudo -u portal ssh-keygen -t ed25519 -N "" -f /home/portal/.ssh/github_deploy -C "portal-vm deploy"
sudo -u portal cat /home/portal/.ssh/github_deploy.pub   # esta es la parte PÚBLICA: se puede copiar
sudo -u portal git -C /home/portal/app remote set-url origin git@github.com:roger1187/inmobiliario_proyecto.git
sudo -u portal bash -c 'printf "Host github.com\n  IdentityFile ~/.ssh/github_deploy\n  IdentitiesOnly yes\n" >> ~/.ssh/config'
sudo -u portal ssh -o StrictHostKeyChecking=accept-new -T git@github.com   # debe saludar con el nombre del repositorio
```

En GitHub, ve a **Settings → Deploy keys → Add deploy key**, pega la llave pública y deja **sin marcar** «Allow write access».
