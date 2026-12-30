# Local Deploy

`deploy/local/` runs the whole app on one machine with Docker Compose, from the
same production images the cluster uses, and loads a cluster backup into it. It
is the fallback for when the homelab is down. For development with hot reload,
use the root `docker-compose.yaml` instead.

```bash
cp deploy/local/.env.example deploy/local/.env    # then set SECRET_KEY
docker compose -f deploy/local/docker-compose.yaml build
deploy/local/restore.sh ~/Backups/lyrics-canvas/lyrics_canvas-<stamp>.dump
```

The web app is then at `http://localhost:8090`. Build the images ahead of time:
the build needs internet access, running them does not (except for the first
Whisper and embedding model downloads).

## Scope

- PostgreSQL + pgvector, migrations, backend, nginx frontend, speech-to-text on CPU.
- One-way restore of a cluster dump, replacing the local database.

Not in scope:

- Copying local changes back to the cluster. Edits made here stay here, and the
  next restore discards them.
- Access from other devices, so the Android app cannot use it.
- TLS. Browsers treat `localhost` as secure, so the microphone works without it.
- The cluster alerts banner (`ALERTMANAGER_URL` stays empty).

## Flow

1. `postgres` starts and becomes healthy.
2. `migrate` runs `alembic upgrade head` once and exits.
3. `backend` starts after `migrate` succeeds; `frontend` serves the SPA and
   proxies `/api` to it; `stt` loads its model in the background.

`restore.sh <file.dump>`:

1. Starts `postgres` and restores the dump into a scratch database, `lyrics_restore`.
2. Stops the backend, drops `lyrics_canvas` and renames the scratch database to it.
3. Starts the stack, which migrates a dump older than the checkout.

## Files

| File | Role |
|---|---|
| `deploy/local/docker-compose.yaml` | The stack; Compose project `lyrics-local`, volumes `pgdata`, `backend-cache`, `stt-models` |
| `deploy/local/restore.sh` | Loads a `pg_dump` custom-format backup |
| `deploy/local/.env.example` | `SECRET_KEY` (required), `POSTGRES_PASSWORD`, `WEB_PORT` |

## Invariants and constraints

- The project name differs from the dev stack's (`lyrics-canvas`), so the two
  never share a database volume.
- The web port is published on `127.0.0.1` only and PostgreSQL is not published.
- A dump that fails to restore leaves the current local database untouched.
- The checkout must be at least as new as the dump's schema; Alembic refuses a
  revision it does not know.
- `POSTGRES_PASSWORD` only takes effect when the `pgdata` volume is created.
- `SECRET_KEY` differs from the cluster's, so browser sessions need a new login.
  Passwords and API tokens come with the dump and keep working.

See [postgres_backup.md](./postgres_backup.md) for where the dumps come from.
