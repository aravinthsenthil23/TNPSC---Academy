# Her Victory production deployment

Use `docker-compose.prod.yml` for the private workspace. Nginx serves the React app and proxies the API over the Compose network. The API processes extraction and verification jobs against PostgreSQL and stores uploaded papers on a persistent volume.

## Configure the host

1. Use a stable Compose project name so upgrades reuse the PostgreSQL and paper volumes.
2. Set `POSTGRES_USER`, `POSTGRES_DB`, a unique `POSTGRES_PASSWORD`, and a unique `SECRET_KEY` of at least 32 characters in the root `.env`. Configure `GEMINI_API_KEY` and the supported models for extraction and verification. If using a separate environment file, use that same path for both `PROD_ENV_FILE` and Compose's `--env-file` option.
3. Place the hostname's certificate chain and private key in `infrastructure/nginx/certs/fullchain.pem` and `infrastructure/nginx/certs/privkey.pem`. Set `TLS_CERT_DIR` if using another directory.
4. Keep `HTTPS_BIND_ADDRESS=127.0.0.1` for a gateway on the same host. If the gateway is remote, bind to a private interface and restrict port 443 to authorized clients at the firewall or gateway. The gateway must authorize access to the UI, API, and paper files because the workspace shares its data across clients.

## Deploy and verify

Back up PostgreSQL and the `mock_test_papers` volume as a matched set before upgrading. Pause uploads and test submissions while taking the backup. Use the same production Compose project for both backups and keep a tested restore procedure.

```sh
docker compose -f docker-compose.prod.yml config -q
docker compose -f docker-compose.prod.yml up -d --build --wait
docker compose -f docker-compose.prod.yml ps
```

The API applies Alembic migrations before serving traffic. Through the private HTTPS hostname, check `/health/live` and `/health/ready`, then open the workspace, upload a sample paper, and verify that it reaches review. Start and submit a test, then reload its results link to confirm navigation and persistence. Review the backend logs for provider failures if answers stay unverified.
