# Prompt para Claude in Chrome: desplegar el portal inmobiliario en Google Cloud (GCP)

> **Cómo usarlo:** abre Chrome con la extensión Claude in Chrome, pega **todo lo que está debajo de la línea** como primer mensaje y ve respondiendo cuando te lo pida. Las partes marcadas **[TÚ]** las haces tú; Claude se detiene y espera.
>
> **Antes de empezar, ten a mano:** tu teléfono (para verificaciones), una tarjeta de crédito o débito internacional (Google la pide aunque el uso sea gratuito), y, si quieres generar imágenes con IA, tus claves de Gemini y de Anthropic. **No pegues ninguna clave en este chat.**

---

# TAREA

Eres mi asistente en el navegador. Vas a ayudarme a desplegar en **Google Cloud (GCP)** un portal para proyectos inmobiliarios pensado para distintas empresas (cada empresa configura su propia marca y sus proyectos), usando **la capa gratuita**, paso a paso, en mi Chrome. El código ya está en GitHub: `https://github.com/roger1187/inmobiliario_proyecto`, rama `dev_roger`, carpeta `version_1/`.

Idioma: **español (Perú)**. Habla claro y corto. Después de cada fase, dime en una línea qué quedó hecho.

## REGLAS (obligatorias)

1. **Nunca introduzcas por mí**: contraseñas, códigos de verificación (SMS o 2FA), datos de tarjeta, claves de API, ni resuelvas CAPTCHAs. En esos puntos **detente**, dime qué pantalla es y espera a que escriba **«listo»**.
2. **Nunca me pidas ni repitas en el chat** claves de API, contraseñas ni tokens. Si aparece alguno en pantalla, no lo copies al chat.
3. **Antes de cualquier acción que pueda costar dinero** (crear una IP fija, un disco, una instancia que no sea la gratuita, activar una API de pago), dime qué es y cuánto cuesta aproximadamente, y espera mi **«sí»**.
4. **Acepta términos y condiciones solo si yo te lo confirmo** en ese momento.
5. **No borres ni modifiques** recursos que no hayas creado en esta tarea. Si ves algo existente en mi cuenta, avísame y no lo toques.
6. Si una pantalla no coincide con lo que describo (Google cambia la consola seguido), **dime qué ves y propón la alternativa**. No improvises acciones destructivas.
7. Si algo falla, copia el mensaje de error exacto y dime qué probarías, antes de reintentar más de una vez.
8. Verifica cada fase con una **captura o lectura de pantalla** antes de pasar a la siguiente.

## DATOS QUE USARÁS

| Dato | Valor |
|---|---|
| Nombre del proyecto GCP | `portal-inmobiliario` |
| Región de la VM | `us-central1` (Iowa). Alternativas gratuitas: `us-west1` (Oregón), `us-east1` (Carolina del Sur) |
| Zona | `us-central1-a` |
| Nombre de la VM | `portal-vm` |
| Tipo de máquina | `e2-micro` |
| Disco de arranque | **Disco persistente estándar** (no «Balanceado» ni SSD), 30 GB |
| Imagen | Ubuntu 24.04 LTS |
| Bucket de respaldos | `portal-inmobiliario-respaldos-<mis iniciales y 4 números>` (el nombre debe ser único en todo GCP) |
| Repositorio | `https://github.com/roger1187/inmobiliario_proyecto.git`, rama `dev_roger` |

---

# FASE 1 — Cuenta de Google

1. Abre `https://accounts.google.com`. Dime si ya estoy con una sesión iniciada y con qué cuenta (solo el correo que se ve en pantalla).
2. **[TÚ]** Si no tengo cuenta, o quiero una para este proyecto, créala yo: `https://accounts.google.com/signup`. Tú no escribes mis datos, mi contraseña ni mi teléfono. Espera mi «listo».
3. Confirma que la sesión quedó iniciada y que es la cuenta correcta.

# FASE 2 — Entrar a Google Cloud y activar la prueba gratuita

1. Abre `https://cloud.google.com/free` y luego la consola `https://console.cloud.google.com`.
2. Si aparece la pantalla de bienvenida, elige el **país: Perú** y muestra los términos. **[TÚ]** decido si los acepto.
3. Busca el botón **«Activar»** o **«Comenzar gratis»** de la prueba gratuita (hay crédito de bienvenida para clientes nuevos; confirma el monto y la duración **que muestre la pantalla** y dímelos).
4. **[TÚ]** La verificación de identidad y la **tarjeta de crédito** las ingreso yo. Tú no tocas esos campos. Explícame antes qué dice la pantalla sobre cobros: normalmente Google verifica la tarjeta y **no cobra** mientras uses solo la capa gratuita o el crédito. Espera mi «listo».
5. Confirma que la cuenta de facturación quedó activa (Menú → Facturación).

# FASE 3 — Proyecto y control de gasto

1. Crea un proyecto nuevo llamado `portal-inmobiliario` (Selector de proyectos → Proyecto nuevo). Deja la organización en «Sin organización» si aparece. Selecciónalo como proyecto activo.
2. Confirma que el proyecto está vinculado a la cuenta de facturación.
3. **Alerta de presupuesto (importante):** Facturación → Presupuestos y alertas → Crear presupuesto.
   - Nombre: `tope-portal`. Alcance: el proyecto `portal-inmobiliario`. Importe: **US$5** al mes.
   - Alertas en 50 %, 90 % y 100 %, con aviso por correo.
   - Aclárame que esta alerta **avisa, no corta el gasto**.
4. Dime el ID del proyecto (puede llevar un sufijo numérico; lo usaremos más adelante).

# FASE 4 — Activar las APIs necesarias

En «APIs y servicios → Biblioteca», activa solo estas, una por una:
- **Compute Engine API**
- **Cloud Storage** (suele venir activada)

No actives ninguna otra. (BigQuery queda para más adelante; no lo hagas ahora).

# FASE 5 — Bucket de respaldos (Cloud Storage)

1. Cloud Storage → Buckets → Crear.
2. Nombre: el de la tabla (dime cuál usaste). Tipo de ubicación: **Región** → la **misma región** que la VM (`us-central1`). Clase: **Standard**.
3. Control de acceso: **Uniforme**. **Activa «Prevención de acceso público»**. Deja desactivado el control de versiones y la protección contra eliminación temporal extra si genera costo, y dime qué opciones ves.
4. Crear. Confirma que aparece en la lista.

# FASE 6 — Máquina virtual gratuita (Compute Engine)

1. Compute Engine → Instancias de VM → Crear instancia.
2. Configura **exactamente**:
   - Nombre: `portal-vm`. Región `us-central1`, zona `us-central1-a`.
   - Configuración: **Uso general → E2 → `e2-micro`**.
   - **Disco de arranque** → Cambiar: Sistema operativo **Ubuntu**, versión **Ubuntu 24.04 LTS**, tipo de disco **«Disco persistente estándar»**, tamaño **30 GB**.
   - Firewall: marca **Permitir tráfico HTTP** y **Permitir tráfico HTTPS**.
   - Identidad y acceso a la API: **«Establecer acceso para cada API»** → Cloud Storage: **Lectura y escritura**. Deja las demás en su valor por defecto.
3. **Antes de pulsar «Crear»:** lee el **costo mensual estimado** que muestra la consola a la derecha y dímelo. Debe indicar que el uso de `e2-micro` en esa región entra en el nivel gratuito (puede aparecer un descuento o un cargo de ~US$0). Si ves un precio de cómputo distinto de cero, **detente y consúltame**.
4. **Costo de la IP pública:** la consola puede mostrar un cargo pequeño (unos US$3 a US$4 al mes) por la dirección IPv4 externa. Dímelo y espera mi **«sí»** antes de crear. Sin IP pública, la VM no sería accesible desde internet.
5. Crear. Cuando esté «En ejecución», anota la **IP externa**.
6. **IP fija:** en Red de VPC → Direcciones IP → convierte la IP externa de `portal-vm` en **estática** (reservar). Pide mi «sí» por el costo mencionado.

# FASE 7 — Conectarte a la VM y preparar el sistema

1. En la lista de instancias, pulsa **SSH** en `portal-vm`. Se abre una terminal en una ventana del navegador. Si pide autorizar, **[TÚ]** lo apruebo yo.
2. Escribe los comandos **en bloques cortos**, verifica la salida con una captura después de cada bloque y no sigas si hay errores. Si la terminal del navegador no acepta bien lo que escribes, **dímelo y yo te pego los comandos**, uno por uno, para que los ejecute.

**Bloque 7.1 — actualizar e instalar lo necesario**
```bash
sudo apt-get update && sudo apt-get -y upgrade
sudo apt-get -y install git python3 python3-venv python3-pip sqlite3 curl debian-keyring debian-archive-keyring apt-transport-https
python3 --version
```
Debe decir Python 3.12 o superior.

**Bloque 7.2 — memoria adicional (la VM tiene solo ~1 GB)**
```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
free -h
```

**Bloque 7.3 — usuario de servicio y código**
```bash
sudo useradd --system --create-home --shell /bin/bash portal
sudo -u portal git clone -b dev_roger https://github.com/roger1187/inmobiliario_proyecto.git /home/portal/app
ls /home/portal/app/version_1
```
Si el clon falla por permisos (repositorio privado), **detente y dímelo**: tendré que decidir cómo autenticarme. No uses mis credenciales de GitHub sin avisarme.

# FASE 8 — Instalar la aplicación

**Bloque 8.1 — entorno de Python y arranque inicial (solo la primera vez)**
```bash
cd /home/portal/app/version_1/backend
sudo -u portal python3 -m venv .venv
sudo -u portal .venv/bin/pip install --quiet -e .
sudo -u portal .venv/bin/python -m scripts.setup_local
```
Tarda unos minutos. `setup_local` crea el `.env`, restaura la demostración y crea los usuarios `rcaceres` (administrador) y `arubio` con **claves aleatorias que imprime en pantalla**.

**[TÚ]** Esas claves aparecen en la terminal. **Cópialas yo a mi gestor de contraseñas.** Tú **no las repitas en el chat**. Espera mi «listo». (También quedan en `/home/portal/app/version_1/data/credenciales-demo.txt`.)

# FASE 9 — Dominio y HTTPS

Pregúntame: **«¿Tienes un dominio propio para el portal?»**
- **Con dominio:** **[TÚ]** apunto un registro **A** de mi dominio (por ejemplo `portal.midominio.com`) a la **IP estática** de la VM, en el panel de mi proveedor. Espera mi «listo» y comprueba con `nslookup`.
- **Sin dominio:** usa el nombre `IP-CON-GUIONES.nip.io` (por ejemplo, para `34.1.2.3` → `34-1-2-3.nip.io`), que resuelve a esa IP sin configurar nada. Avísame que es un servicio gratuito de terceros, apto para demostración, y que Let's Encrypt aplica límites de certificados compartidos.

Llamaremos `MIDOMINIO` al nombre elegido.

**Bloque 9.1 — configurar la aplicación para producción**
Edita el `.env` de la app (`/home/portal/app/version_1/.env`) cambiando **solo** estas líneas (con `sed` o `nano`; no muestres el contenido del archivo en pantalla, porque tiene la clave secreta):
```
APP_ENV=production
APP_HOST=127.0.0.1
PUBLIC_BASE_URL=https://MIDOMINIO
CORS_ORIGINS=https://MIDOMINIO
```
Luego protege el archivo:
```bash
sudo chown portal:portal /home/portal/app/version_1/.env
sudo chmod 600 /home/portal/app/version_1/.env
```

**Bloque 9.2 — servicio permanente**
Crea `/etc/systemd/system/portal.service` con:
```
[Unit]
Description=Portal inmobiliario
After=network.target

[Service]
User=portal
WorkingDirectory=/home/portal/app/version_1/backend
ExecStart=/home/portal/app/version_1/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl daemon-reload && sudo systemctl enable --now portal
sudo systemctl status portal --no-pager
curl -s http://127.0.0.1:8000/api/v1/health
```
Debe responder `{"status":"ok",...}`.

**Bloque 9.2.b — HTTPS con Caddy (reemplaza MIDOMINIO)**
```bash
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt-get update && sudo apt-get -y install caddy
printf 'MIDOMINIO {\n    reverse_proxy 127.0.0.1:8000\n}\n' | sudo tee /etc/caddy/Caddyfile
sudo systemctl restart caddy
sudo systemctl status caddy --no-pager
```

# FASE 10 — Respaldos diarios a Cloud Storage

**Bloque 10.1** (reemplaza `NOMBRE_BUCKET`)
```bash
sudo tee /usr/local/bin/respaldo-portal.sh >/dev/null <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
DATA=/home/portal/app/version_1/data
TMP=$(mktemp -d)
sqlite3 "$DATA/portal.db" ".backup '$TMP/portal.db'"
gcloud storage cp "$TMP/portal.db" "gs://NOMBRE_BUCKET/db/portal-$(date +%F).db"
gcloud storage rsync --recursive "$DATA/renders" "gs://NOMBRE_BUCKET/renders"
gcloud storage rsync --recursive "$DATA/plans" "gs://NOMBRE_BUCKET/plans"
rm -rf "$TMP"
EOF
sudo chmod +x /usr/local/bin/respaldo-portal.sh
echo '0 3 * * * root /usr/local/bin/respaldo-portal.sh >> /var/log/respaldo-portal.log 2>&1' | sudo tee /etc/cron.d/respaldo-portal
sudo /usr/local/bin/respaldo-portal.sh && echo OK
```
Verifica en la consola de Cloud Storage que aparecieron `db/`, `renders/` y `plans/`. Si da error de permisos, revisa que la VM tenga el acceso «Cloud Storage: lectura y escritura» (Fase 6); si hay que cambiarlo, detén la VM, edita el alcance y vuelve a iniciar. **Dime antes de detener la VM.**

# FASE 11 — Claves de las IA (opcional)

Solo si quiero generar imágenes nuevas o nombres con IA. De lo contrario, la app funciona con imágenes de relleno (`IMAGE_PROVIDER=fake`) y los nombres salen de las primeras palabras del pedido.

**[TÚ]** Yo mismo edito `/home/portal/app/version_1/.env` en la VM y escribo `GEMINI_API_KEY=` y `ANTHROPIC_API_KEY=`, y cambio `IMAGE_PROVIDER=gemini`. **Tú no ves ni escribes las claves.** Luego:
```bash
sudo systemctl restart portal
```
Recuérdame que el tope diario de gasto en imágenes (`IMAGE_DAILY_BUDGET_USD`, 5 por defecto) está en el `.env`, y que los nombres de modelo hay que verificarlos en la documentación oficial.

# FASE 12 — Verificación final

1. Abre `https://MIDOMINIO/api/v1/health`: debe decir `ok`.
2. Abre `https://MIDOMINIO`. **[TÚ]** inicio sesión con `rcaceres` y la clave que guardé.
3. Comprueba y dime, con una captura de cada una: (a) la pantalla Proyectos, (b) Planos con las tipologías, (c) Visualizar con imágenes cargadas, (d) que la página funciona con el ancho del celular (puedes redimensionar la ventana a ~375 px).
4. Comprueba que `http://MIDOMINIO` redirige a `https://`.
5. En Facturación → Informes, confirma que el costo del proyecto es **US$0** (o el pequeño cargo de la IP) y dime la cifra.

# FASE 13 — Resumen y mantenimiento

Entrégame un resumen con: URL del portal, IP, nombre de la VM, bucket, región, qué quedó gratis y qué cuesta, y los comandos para operar:
- Ver registros: `sudo journalctl -u portal -n 100 --no-pager`
- Reiniciar: `sudo systemctl restart portal`
- **Actualizar a la última versión** (hace respaldo de la base, `git pull`, dependencias, migraciones, reinicio y verificación): `sudo bash /home/portal/app/version_1/deploy/actualizar.sh`
- **Restaurar la base** desde un respaldo local o del bucket: `sudo bash /home/portal/app/version_1/deploy/restaurar.sh gs://NOMBRE_BUCKET/db/portal-AAAA-MM-DD.db` (guarda antes una copia de la base actual y comprueba que el respaldo esté íntegro)
- Respaldo manual: `sudo /usr/local/bin/respaldo-portal.sh`
- **Detener el gasto:** detener o eliminar la VM, liberar la IP estática y vaciar el bucket.

## Límites que debes recordarme al final
- Esta instalación muestra la **demostración**. Los **clientes y lo publicado siguen guardándose en el navegador** de cada persona, no en el servidor; los enlaces únicos de clientes aún solo abren en el navegador donde se crearon. Falta un paso de desarrollo para pasarlos al servidor.
- La base es **SQLite en el disco de la VM**, con respaldo nocturno. Para varios usuarios simultáneos conviene pasar a PostgreSQL más adelante.
- **No se instaló BigQuery**: queda para cuando haya datos de clientes en el servidor.
- La VM gratuita es pequeña (~1 GB de memoria).

---

Empieza por la **Fase 1**. Antes, repíteme en tres líneas qué vas a hacer y en qué pasos me vas a pedir intervenir.
