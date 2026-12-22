# Scripts

Runs single-file Python scripts, either as **cron jobs** or as **web servers**, each one in its own sandboxed container.

- Every script is one executable file that brings its own shebang. The runner's entrypoint doesn't know any language: it just executes `/app/main.<ext>`. For now scripts are Python, using `#!/usr/bin/env -S uv run --script` with dependencies declared inline ([PEP 723](https://peps.python.org/pep-0723/)).
- All scripts share one runner image (`runner/`) with uv, a default Python and [supercronic](https://github.com/aptible/supercronic). If a script's `requires-python` excludes the bundled Python, uv downloads a matching one into that script's cache volume on the first run.
- Each script container runs under **gVisor** (`runtime: runsc`) as `nobody`. It has a read-only root filesystem, no capabilities, CPU/memory/pid limits and its own network, so scripts can't reach each other. The hardening lives in `sandbox.yaml`, and every service extends it.

## Host prerequisite: gVisor

gVisor must be installed on the VPS and registered with Docker once, before the first deployment (see the [official docs](https://gvisor.dev/docs/user_guide/install/)):

```bash
curl -fsSL https://gvisor.dev/archive.key | sudo gpg --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases release main" \
  | sudo tee /etc/apt/sources.list.d/gvisor.list > /dev/null
sudo apt-get update && sudo apt-get install -y runsc
sudo runsc install          # adds the runsc runtime to /etc/docker/daemon.json
sudo systemctl reload docker
docker run --rm --runtime=runsc hello-world   # smoke test
```

gVisor can't reach Docker's embedded DNS server (`127.0.0.11`) on user-defined networks ([gvisor#7469](https://github.com/google/gvisor/issues/7469)), so `sandbox.yaml` mounts `resolv.conf` with public resolvers into every script container. As a result, scripts can't resolve other containers by name.

## Writing a script

A script lives in `src/<name>/main.py` (exactly one `main` or `main.*` file per directory) and follows these conventions:

| What | Where / how |
|---|---|
| Execution | First line `#!/usr/bin/env -S uv run --script`, and the file must be executable (`chmod +x`; git keeps the bit) |
| Dependencies | PEP 723 header right below the shebang (`uv add --script src/<name>/main.py <pkg>`). Keep `requires-python` loose (e.g. `>=3.12`). |
| Persistent state | `/state` (per-script volume). It's the working directory. |
| Scratch files | `/tmp` (tmpfs, 64 MB). Everything else is read-only. |
| Secrets | `/run/secrets/<name>`, read with `Path("/run/secrets/<name>").read_text().strip()` |
| Config | Environment variables set in `compose.yaml`. Deployment-specific values that shouldn't be committed (IDs, addresses) are interpolated from `scripts/.env` (gitignored, template in `.env.example`) |
| Logging | Print to stdout/stderr (`docker compose logs <name>`) |
| Cron jobs | Run once and exit. Exit non-zero on failure. Runs never overlap. |
| Web servers | Listen on `0.0.0.0:$PORT` and keep running |

See `src/_example-cron` and `src/_example-web` (wired up in `compose.examples.yaml`).

Run a script locally, outside the sandbox, while developing:

```bash
./src/<name>/main.py
```

Dependencies are installed on the first run, not at container start. So a script with a broken dependency only fails when it first runs; check `docker compose logs <name>` after deploying.

### Tests

Tests live in `test/<name>/` (mirroring `src/<name>/`) and run with pytest, using the dependencies from the script's own PEP 723 header:

```bash
uv run --no-project --with pytest --with-requirements src/<name>/main.py pytest test/<name>
```

They load the script as a module (see `test/noise-complaints/conftest.py`) and fake every external service, so they need no network or credentials.

## Adding a script to `compose.yaml`

Each script needs a service, its own network and a cache volume. Add a state volume only if the script needs one:

```yaml
services:
  my-script:
    extends: { file: sandbox.yaml, service: sandbox }
    environment:
      SCHEDULE: "*/5 * * * *"     # cron mode. Omit for server mode.
    volumes:
      - ./src/my-script:/app:ro
      - my-script-cache:/cache
      - my-script-state:/state
    secrets: [my_api_key]
    networks: [my-script]

volumes:
  my-script-cache:
  my-script-state:

networks:
  my-script:

secrets:
  my_api_key:
    file: creds/my_api_key
```

The schedule uses the standard 5-field cron syntax, evaluated in `TZ` (Europe/Vienna by default). You can override `mem_limit`, `cpus` etc. per service if a script needs more than the defaults in `sandbox.yaml`.

**Web servers** are exposed through the infra reverse proxy like any other service. Set `PORT`, `VIRTUAL_HOST`, `LETSENCRYPT_HOST` and `VIRTUAL_PORT` (same value as `PORT`), and add the `proxy-tier` network (declared as `external: true`) next to the script's own network.

**Secrets**: Compose mounts secret files with their host permissions, and scripts run as uid 65534. So make each secret file readable for that user, without making it readable for everyone:

```bash
openssl rand -base64 32 > creds/my_api_key   # or paste the real value
sudo chown 65534:65534 creds/my_api_key && sudo chmod 400 creds/my_api_key
```

## Deploying and updating

```bash
docker compose up -d --build
```

- **Script code changed** (`git pull`): cron scripts pick up the new code on their next run because the directory is mounted. New dependencies are installed automatically. Web servers need `docker compose restart <name>`.
- **`compose.yaml` changed**: `docker compose up -d`.
- **Runner image updates** (base image, uv, Python): `docker compose build --pull && docker compose up -d`. Watchtower doesn't cover this image because it's built locally.

The examples live in a separate `compose.examples.yaml` (its own compose project), so they never start with the real scripts. To try them on a machine without gVisor (e.g. the dev container):

```bash
SCRIPTS_RUNTIME=runc docker compose -f compose.examples.yaml up --build
curl localhost:8080/
```
