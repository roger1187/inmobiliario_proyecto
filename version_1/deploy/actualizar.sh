#!/usr/bin/env bash
# Actualiza el portal en la VM a la última versión de la rama y reinicia el servicio.
#
# Uso (en la VM):  sudo bash /home/portal/app/version_1/deploy/actualizar.sh
#
# Pasos: respaldo de la base -> git pull -> dependencias -> migraciones -> reinicio -> verificación.
# Si algo falla, se detiene y muestra cómo volver atrás. Nunca toca la carpeta data/ salvo el
# respaldo y las migraciones de la base.
set -euo pipefail

APP_DIR="${APP_DIR:-/home/portal/app}"
SERVICE="${SERVICE:-portal}"
APP_USER="${APP_USER:-portal}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8000/api/v1/health}"
HEALTH_TRIES="${HEALTH_TRIES:-15}"

VERSION_DIR="$APP_DIR/version_1"
BACKEND_DIR="$VERSION_DIR/backend"
DB_FILE="$VERSION_DIR/data/portal.db"
BACKUP_DIR="$VERSION_DIR/data/respaldos"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_FILE="$BACKUP_DIR/antes-de-actualizar-$STAMP.db"

if [ "$(id -u)" -ne 0 ]; then
  echo "Ejecuta con sudo: sudo bash $0" >&2
  exit 1
fi

echo "1/6 Respaldo de la base en $BACKUP_FILE"
if [ -f "$DB_FILE" ]; then
  sudo -u "$APP_USER" mkdir -p "$BACKUP_DIR"
  sudo -u "$APP_USER" sqlite3 "$DB_FILE" ".backup '$BACKUP_FILE'"
else
  echo "   (no hay base todavía; se omite el respaldo)"
fi

echo "2/6 Código nuevo (git pull)"
PREVIOUS="$(sudo -u "$APP_USER" git -C "$APP_DIR" rev-parse --short HEAD)"
sudo -u "$APP_USER" git -C "$APP_DIR" pull --ff-only
CURRENT="$(sudo -u "$APP_USER" git -C "$APP_DIR" rev-parse --short HEAD)"
echo "   $PREVIOUS -> $CURRENT"

echo "3/6 Dependencias"
sudo -u "$APP_USER" "$BACKEND_DIR/.venv/bin/pip" install --quiet -e "$BACKEND_DIR"

echo "4/6 Migraciones de la base"
(cd "$BACKEND_DIR" && sudo -u "$APP_USER" .venv/bin/alembic upgrade head)

echo "5/6 Reinicio del servicio"
systemctl restart "$SERVICE"

echo "6/6 Verificación"
for _ in $(seq 1 "$HEALTH_TRIES"); do
  if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
    echo "Listo: el portal responde en la versión $CURRENT."
    exit 0
  fi
  sleep 2
done

echo "ERROR: el portal no respondió después de actualizar." >&2
echo "Revisa:    sudo journalctl -u $SERVICE -n 100 --no-pager" >&2
echo "Volver al código anterior:  sudo -u $APP_USER git -C $APP_DIR checkout $PREVIOUS" >&2
echo "Restaurar la base:          sudo bash $VERSION_DIR/deploy/restaurar.sh $BACKUP_FILE" >&2
exit 1
