# Abre un túnel cifrado y local hacia la base de Cloud SQL del portal (Cloud SQL Auth Proxy).
# Uso (desde cualquier carpeta):  .\version_1\backend\scripts\cloudsql_proxy.ps1
# Deja la ventana abierta mientras trabajas; Ctrl+C la cierra. Luego conéctate a 127.0.0.1:5433.
# Requiere haber iniciado sesión con gcloud (gcloud auth login) con una cuenta con permiso de
# "Cliente de Cloud SQL". El binario está en version_1\tools\ (no se sube a git).

$versionDir = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$proxy = Join-Path $versionDir "tools\cloud-sql-proxy.exe"
$instance = "portal-inmobiliario-516615:us-central1:portal-db"
$port = 5433

if (-not (Test-Path $proxy)) {
    Write-Error "Falta $proxy. Descárgalo según version_1\docs\ACCESO_CLOUD_SQL.md."
    exit 1
}
$gcloudBin = Join-Path $env:LOCALAPPDATA "Google\Cloud SDK\google-cloud-sdk\bin"
if (Test-Path $gcloudBin) { $env:PATH = "$env:PATH;$gcloudBin" }
& $proxy --gcloud-auth --port $port $instance
