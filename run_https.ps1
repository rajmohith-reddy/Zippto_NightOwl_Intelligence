# Launch Zippto NightOwl Intelligence locally over HTTPS (https://localhost:8501)
# Note: Do NOT commit certs/ or set sslCertFile in .streamlit/config.toml (breaks cloud deploys).
$ErrorActionPreference = "Stop"
if (-not (Test-Path "certs\localhost.crt") -or -not (Test-Path "certs\localhost.key")) {
    New-Item -ItemType Directory -Force -Path "certs" | Out-Null
    openssl req -x509 -newkey rsa:2048 -nodes `
        -keyout "certs\localhost.key" `
        -out "certs\localhost.crt" `
        -days 365 -subj "/CN=localhost" `
        -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
}
.\.venv\Scripts\streamlit.exe run app.py `
    --server.sslCertFile "certs\localhost.crt" `
    --server.sslKeyFile "certs\localhost.key"
