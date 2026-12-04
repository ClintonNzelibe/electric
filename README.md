# Ekenedilichukwu Global Concept

Flask serves the original Jinja templates and bundled images. MySQL stores site settings, administrators, services, projects, contact messages and quote requests.

## Local setup

Use Python 3.12 and Docker Compose v2. From the repository root, create an isolated environment (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On Linux and macOS, use `python3.12 -m venv .venv` and run the commands with `.venv/bin/python`.

If a local `.env` does not exist, copy `.env.example`. Generate three separate random values (run `python -c "import secrets; print(secrets.token_hex(48))"` independently for each). Set `SECRET_KEY`, `MYSQL_PASSWORD`, and `MYSQL_ROOT_PASSWORD`. Use the same generated application database password in `MYSQL_URL`. Keep `.env` private and ignored. If you change the host port, update both `MYSQL_LOCAL_PORT` and `MYSQL_URL`. The Compose database uses a named volume and binds to loopback. MySQL applies its bootstrap credentials only when the volume is first initialized.

```powershell
docker compose up -d --wait db
.\.venv\Scripts\python.exe -m flask --app elec:create_app db upgrade
.\.venv\Scripts\python.exe -m flask --app elec:create_app init-settings
.\.venv\Scripts\python.exe -m flask --app elec:create_app create-admin
.\.venv\Scripts\python.exe -m flask --app elec:create_app run --host 127.0.0.1 --port 5050
```

Open `http://127.0.0.1:5050/` and visit `/admin/login` for administration. The admin command prompts for the password without echo and rejects duplicate usernames. The settings command is safe to rerun because it preserves the existing row. Stop the database with `docker compose stop db` to retain the volume. Contact and quote submissions appear in the admin panel. The application has no outgoing email integration.

### Docker-only alternative

Generate the local `.env` values as described above, then run:

```console
docker compose --profile app build app
docker compose --profile app run --rm app python -m flask --app elec:create_app db upgrade
docker compose --profile app run --rm app python -m flask --app elec:create_app init-settings
docker compose --profile app run --rm app python -m flask --app elec:create_app create-admin
docker compose --profile app up -d app
```

The local app listens at the same loopback URL and keeps uploads in the `upload_data` volume. The database and app compose services are intended for local use.

## Production configuration

Use Linux and Python 3.12. Install the requirements, run the migration as a separate release job with DDL privileges, then run `init-settings` and provision an administrator through a trusted terminal before opening access. Give the web process a dedicated database login with application DML privileges. Start the process with `gunicorn -c gunicorn.conf.py starter:app`.

| Setting | Production value |
| --- | --- |
| `APP_ENV` | Leave unset or set `production` for secure cookies and verified MySQL TLS. |
| `SECRET_KEY` | Fresh random value of at least 32 characters from the secret store. |
| `MYSQL_URL` | Private MySQL URL, with percent-encoded credentials where required. |
| `MYSQL_SSL_CA` | Path to the MySQL provider's CA certificate. Connect using a hostname that matches the server certificate. |
| `TRUSTED_HOSTS` | Comma-separated public and required health-check hostnames. |
| `TRUSTED_PROXY_HOPS` | Exact number of trusted proxies setting forwarded client IP and HTTPS scheme. Defaults to 0. Enable only when clients cannot reach Gunicorn directly and ingress sanitizes forwarded headers. |
| `UPLOAD_ROOT` | Persistent, writable absolute path outside the static directory. Back up public media and private quote attachments with the database. |
| `RATELIMIT_STORAGE_URI` | Shared Redis URI for multi-worker deployments. Local development uses in-process counters. |
| `PORT`, `WEB_CONCURRENCY` | Gunicorn port and worker count. Defaults are 8000 and 2. |

Terminate HTTPS at ingress and configure the proxy for the app's 12 MiB request cap. Use `/health` for process liveness and `/ready` for database and settings readiness. Set HTTPS redirects and HSTS at ingress. Keep per-environment databases, keys, Redis, and upload storage separate. Scope access to quote attachments to authenticated administrators. Re-run package auditing in the release environment and include backups and restore tests in operations.

## Railway release runbook

The legacy `/index/` route displays a standalone demo sign-in screen and is available only in local mode. The production administrator signs in at `/admin/login`.

Use a client-owned Railway project with a single region and three services named `powerhouse-web`, `mysql`, and `redis`. Keep the database and Redis private. The web service needs one replica because its media volume can be mounted by only one replica. A redeploy with a mounted volume can briefly interrupt service.

1. After release approval, create the project and services. For MySQL use the official `mysql:8.4` image with a volume at `/var/lib/mysql`. Before its first start, set `MYSQL_DATABASE=powerhouse`, `MYSQL_USER=powerhouse_migrate`, `MYSQL_PASSWORD` and `MYSQL_ROOT_PASSWORD`. Generate a different random hex value for each password. Add Railway's Redis template under the service name `redis` and keep its generated private `REDIS_URL`. Leave public TCP proxies disabled for both services.
2. After MySQL is ready, connect to the MySQL service through Railway SSH. From its shell, run `MYSQL_HISTFILE=/dev/null mysql -uroot -p` and enter the root password when prompted. Create the runtime account using a third random hex password, then put that password in the web service's sealed `MYSQL_URL` variable. These statements apply to the new schema only.

   ```sql
   CREATE USER 'powerhouse_app'@'%' IDENTIFIED BY '<third-random-hex-password>';
   GRANT SELECT, INSERT, UPDATE, DELETE ON powerhouse.* TO 'powerhouse_app'@'%';
   ```

3. Prepare `powerhouse-web` with the repository root and the Dockerfile builder. Set the deployment fields in the Railway service dashboard using the table below. Attach one volume at `/app/instance/uploads`. Keep the web service private while configuring it. Set the variables in the table. Railway mounts the volume as root, so the runtime wrapper adjusts only its root directory and then runs Gunicorn as the unprivileged `powerhouse` account.
4. After approval, deploy the reviewed source. From a clean checkout you can use `railway up --service powerhouse-web --environment production` after linking the correct project. Leave the default Git ignore handling enabled. The configured pre-deploy command runs `db upgrade` and `init-settings` before the web service starts. It does not need the media volume. Railway gates traffic on `/ready`, which checks MySQL, site settings, and Redis. Use `/health` for process liveness.
5. Once the private deployment is healthy, run `railway ssh --service powerhouse-web --environment production`. Inside the remote shell, run `python -m flask --app elec:create_app create-admin` and enter a new, unique production password at the prompt. The local administrator is independent. Check `curl -fsS http://127.0.0.1:8000/ready` if curl is installed, or use `python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:8000/ready').status)"`.
6. Enable and test backups for the MySQL and media volumes. After public-release approval, add the domain and Railway-provided DNS records. Verify HTTPS, administrator login, a controlled form submission, private attachment access, and rate limiting across two different client IPs. Enable external uptime monitoring because Railway's deployment health check runs at startup. Review the deployment and database backup before rollback, since rolling back an app image does not reverse migrations.

Railway has deprecated legacy Config as Code. Use these settings on new services. The checked-in `railway.toml` records their equivalent for existing legacy services until Railway's cutoff. [Railway Config as Code documentation](https://docs.railway.com/config-as-code)

| Web-service setting | Value |
| --- | --- |
| Builder / Dockerfile | Dockerfile at the repository root |
| Pre-deploy command | `python /app/deploy/railway_release.py migrate` |
| Start command | `python /app/deploy/railway_release.py start` |
| Healthcheck path / timeout | `/ready` / `300` seconds |
| Replicas | `1` |
| Target port | `8000` |

| Web-service variable | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `SECRET_KEY` | New independent random signing key. Store as a sealed variable. |
| `MYSQL_URL` | `mysql+pymysql://powerhouse_app:<app-hex-password>@mysql.railway.internal:3306/powerhouse?charset=utf8mb4`. Store as a sealed variable. |
| `MIGRATION_MYSQL_URL` | `mysql+pymysql://powerhouse_migrate:<migration-hex-password>@mysql.railway.internal:3306/powerhouse?charset=utf8mb4`. Store as a sealed variable. |
| `MYSQL_TLS_MODE` | `railway-private` for the same-environment encrypted Railway mesh. The app rejects non-Railway MySQL and Redis hosts in this mode. For a provider with verified MySQL TLS, use `verify` and set `MYSQL_SSL_CA` to its CA certificate path. |
| `RATELIMIT_STORAGE_URI` | `${{redis.REDIS_URL}}` using the private, password-protected URL. |
| `UPLOAD_ROOT` | `/app/instance/uploads` |
| `RAILWAY_RUN_UID` | `0` so the startup wrapper can prepare the media mount and drop privileges. |
| `TRUSTED_HOSTS` | Start with `healthcheck.railway.app,localhost,127.0.0.1`. Append each exact authorized web hostname when assigning domains. |
| `TRUSTED_PROXY_HOPS` | `1` when Railway's HTTP edge is the sole ingress. Keep public TCP access disabled for the web service, too. |
| `PORT` | `8000`, matching the Gunicorn listener and Railway target port. |
| `WEB_CONCURRENCY` | `2` initially. Keep the Railway service at one replica. |

Railway reference variables resolve by service name. Adjust the references and private DNS names if services are renamed. Confirm that the two database URLs point to the same environment and schema before the first migration. Keep production URLs, backups, uploaded media, and `.env` files out of Git and release bundles. Rotate any still-active credentials that appear in prior Git history.

Official references: [MySQL](https://docs.railway.com/databases/mysql), [Redis](https://docs.railway.com/databases/redis), [private networking](https://docs.railway.com/networking/private-networking), [volumes](https://docs.railway.com/volumes), [deployments](https://docs.railway.com/cli/up), and [health checks](https://docs.railway.com/deployments/healthchecks).

## Integration checks

The integration suite requires a separate, empty MySQL schema named `powerhouse_qa_<suffix>` on a local database server. Set `POWERHOUSE_QA_MYSQL_URL` to that schema and run `python -m unittest discover -s tests -v` from the repository root. The suite migrates the scratch schema and creates temporary test rows there. Use a new empty schema for each run. Audit installed application dependencies with `pip-audit -r requirements.txt` from a separate audit environment.

## Content that needs client input

The fresh database starts with the company name, slogan and description already present in the original templates. Git includes 12 bundled images and the original static service cards, page layouts and styling. Git does not provide database-managed service descriptions or images, project entries or before/after photos, custom logos or hero images, contact details, map address, WhatsApp or social links, administrator accounts or submission history. The client can supply approved current content in the admin panel. No sample records are seeded.
