#!/usr/bin/env bash
# Restaura la base de datos del portal desde un respaldo y reinicia el servicio.
#
# Uso (en la VM):
#   sudo bash restaurar.sh /ruta/al/respaldo.db
#   sudo bash restaurar.sh gs://NOMBRE_BUCKET/db/portal-2026-12-03.db
#
# Antes de reemplazar la base actual guarda una copia suya en data/respaldos/.
set -euo pipefail

APP_DIR="${APP_DIR:-/home/portal/app}"
SERVICE="${SERVICE:-portal}"
APP_USER="${APP_USER:-portal}"

VERSION_DIR="$APP_DIR/version_1"
DB_FILE="$VERSION_DIR/data/portal.db"
BACKUP_DIR="$VERSION_DIR/data/respaldos"
STAMP="$(date +%Y%m%d-%H%M%S)"

if [ "$(id -u)" -ne 0 ]; then
  echo "Ejecuta con sudo: sudo bash $0 <respaldo>" >&2
  exit 1
fi
if [ "$#" -ne 1 ]; then
  echo "Uso: sudo bash $0 <archivo.db | gs://bucket/ruta.db>" >&2
  exit 1
fi

SOURCE="$1"
TMP_FILE="$(mktemp)"
trap 'rm -f "$TMP_FILE"' EXIT

if [[ "$SOURCE" == gs://* ]]; then
  echo "Descargando $SOURCE"
  gcloud storage cp "$SOURCE" "$TMP_FILE"
else
  cp "$SOURCE" "$TMP_FILE"
fi

if [ "$(sqlite3 "$TMP_FILE" 'PRAGMA integrity_check;')" != "ok" ]; then
  echo "ERROR: el respaldo no pasó la verificación de integridad. No se restauró nada." >&2
  exit 1
fi

echo "Deteniendo el servicio"
systemctl stop "$SERVICE"

if [ -f "$DB_FILE" ]; then
  sudo -u "$APP_USER" mkdir -p "$BACKUP_DIR"
  cp "$DB_FILE" "$BACKUP_DIR/antes-de-restaurar-$STAMP.db"
  echo "La base actual quedó guardada en $BACKUP_DIR/antes-de-restaurar-$STAMP.db"
fi

rm -f "$DB_FILE-wal" "$DB_FILE-shm"
install -o "$APP_USER" -g "$APP_USER" -m 600 "$TMP_FILE" "$DB_FILE"

echo "Iniciando el servicio"
systemctl start "$SERVICE"
echo "Listo: base restaurada desde $SOURCE."
