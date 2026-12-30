#!/usr/bin/env bash
# Load a cluster backup (pg_dump custom format, e.g. from ~/Backups/lyrics-canvas)
# into the local stack, replacing the local database. The dump is restored into a
# scratch database first and swapped in only if that succeeds, so a bad dump
# leaves the current data alone. Changes made locally since the last restore are lost.
#
#   deploy/local/restore.sh ~/Backups/lyrics-canvas/lyrics_canvas-<stamp>.dump
set -euo pipefail

dump=${1:?usage: restore.sh <file.dump>}
[[ -r $dump ]] || { echo "cannot read $dump" >&2; exit 1; }
compose=(docker compose -f "$(dirname "$0")/docker-compose.yaml")
sql() { "${compose[@]}" exec -T postgres psql -U lyrics -d postgres -v ON_ERROR_STOP=1 -qc "$1"; }

"${compose[@]}" up -d --wait postgres
sql 'DROP DATABASE IF EXISTS lyrics_restore'
sql 'CREATE DATABASE lyrics_restore'
"${compose[@]}" exec -T postgres pg_restore -U lyrics -d lyrics_restore \
  --no-owner --no-privileges --exit-on-error < "$dump"

"${compose[@]}" stop backend
sql 'DROP DATABASE IF EXISTS lyrics_canvas WITH (FORCE)'
sql 'ALTER DATABASE lyrics_restore RENAME TO lyrics_canvas'
"${compose[@]}" up -d
echo "restored $(basename "$dump")"
