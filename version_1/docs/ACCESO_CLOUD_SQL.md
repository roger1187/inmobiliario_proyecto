# Acceso a la base de datos en Cloud SQL desde tu computadora (VS Code)

La base del portal en la nube es una instancia **Cloud SQL (PostgreSQL 16)**: `portal-db`, proyecto
`portal-inmobiliario-516615`, región `us-central1`, base `portal`, usuario `portal_app`.
No tiene ninguna red autorizada: **solo se entra por el Cloud SQL Auth Proxy**, que cifra la conexión y
exige una cuenta de Google con permiso. Sin el proxy, la base no responde desde internet.

## 1. Abrir el túnel

1. Inicia sesión una vez: `gcloud auth login` (con la cuenta del proyecto).
2. Ejecuta, y deja la ventana abierta:

   ```powershell
   .\version_1\backend\scripts\cloudsql_proxy.ps1
   ```

   Debe decir «ready for new connections» y escuchar en `127.0.0.1:5433`.
   Si falta `version_1\tools\cloud-sql-proxy.exe`, descarga el binario oficial `cloud-sql-proxy.x64.exe`
   de Google (<https://github.com/GoogleCloudPlatform/cloud-sql-proxy/releases>) y guárdalo con ese nombre.

## 2. Conectar VS Code

Instala una extensión de PostgreSQL (por ejemplo «PostgreSQL» de Microsoft o «SQLTools» con su controlador
de PostgreSQL) y crea una conexión con:

| Campo | Valor |
|---|---|
| Host | `127.0.0.1` |
| Puerto | `5433` |
| Base de datos | `portal` |
| Usuario | `portal_app` |
| Clave | está en `version_1\data\cloudsql-credenciales.txt` (carpeta ignorada por git) |
| SSL | no hace falta: el túnel ya va cifrado |

## 3. Usar la base con el portal en local

Con el túnel abierto, en `version_1\.env` pon (la clave va solo ahí, nunca en git):

```
DATABASE_URL=postgresql+psycopg://portal_app:<clave>@127.0.0.1:5433/portal
```

## Reglas

- La clave se guarda solo en `data\cloudsql-credenciales.txt` y en el `.env` de cada máquina. No se pega en chats ni en git.
- La bitácora `audit_log` es de solo inserción también aquí: la base rechaza modificarla o borrarla.
- Cambiar tablas se hace **solo con migraciones** (`alembic upgrade head`), nunca a mano desde el editor.
- La instancia tiene protección contra borrado y respaldos automáticos diarios (03:00 UTC).
