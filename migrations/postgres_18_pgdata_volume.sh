#!/usr/bin/env bash
# Move an existing PostgreSQL 18+ cluster from the old volume root into
# MAJOR/docker after the official Docker image layout change from
#
# https://github.com/docker-library/postgres/pull/1259
#
# Run from the project directory, once per environment whose db volume still
# has the old PGDATA layout at the volume root.
#
# The Compose project must already be down:
#   docker compose -f devel.yaml down
#   ./migrate-pgdata-volume.sh
#   docker compose -f devel.yaml up -d
# Repeat with COMPOSE_FILE=prod.yaml / test.yaml in prod and test environments.

set -euo pipefail

cd "$(dirname "$0")"

# I think we can safely skip users on compose v1. Would they update pg but not compose?
docker_compose_version="$(docker compose version --short)"
if [[ "${docker_compose_version%%.*}" -lt 2 ]]; then
  echo "This machine has Docker Compose ${docker_compose_version}; v2+ is required." >&2
  exit 1
fi

postgres_version="${PG_MAJOR:-}"
if [[ -z "${postgres_version}" ]]; then
  count="$(sed -n 's/^postgres_version:[[:space:]]*//p' .copier-answers.yml | wc -l)"
  if [[ "$count" -ne 1 ]]; then
    echo "Expected exactly one postgres_version in .copier-answers.yml, found ${count}." >&2
    exit 1
  fi
  postgres_version="$(sed -n 's/^postgres_version:[[:space:]]*//p' .copier-answers.yml)"
  postgres_version="${postgres_version#\"}"
  postgres_version="${postgres_version%\"}"
  postgres_version="${postgres_version#\'}"
  postgres_version="${postgres_version%\'}"
fi

if [[ -z "${COMPOSE_FILE:-}" ]]; then
  COMPOSE_FILE=devel.yaml
fi

compose=(docker compose -f "${COMPOSE_FILE}")

# Check that nothing in the project is running.
# Note: if you stopped the project instead of downing it for some reason,
# be sure to use up, not start, to get things going again after migration.
if [[ -n "$("${compose[@]}" ps -q)" ]]; then
  echo "Compose project is still running (${COMPOSE_FILE})." >&2
  echo "down first, then rerun this script:" >&2
  echo "  ${compose[*]} down" >&2
  exit 1
fi

# Resolve the real Docker volume for the db service.
vol=""
vol_count=0
while IFS= read -r name; do
  [[ -n "$name" ]] || continue
  label="$(docker volume inspect -f '{{index .Labels "com.docker.compose.volume"}}' "$name")"
  # To avoid confusion, the label is the name of the volume, not the service,
  # so if you have renamed the volume, this needs to be changed to match.
  if [[ "$label" == "db" ]]; then
    vol="$name"
    vol_count=$((vol_count + 1))
  fi
done < <("${compose[@]}" volumes -q)
if [[ "$vol_count" -ne 1 ]]; then
  echo "Expected exactly one db volume for ${COMPOSE_FILE}, found ${vol_count}." >&2
  exit 1
fi

echo "Moving PGDATA in ${vol} to ${postgres_version}/docker/..."
docker run --rm -v "${vol}:/vol" alpine:3.25 sh -ec "
  if [ -f /vol/${postgres_version}/docker/PG_VERSION ]; then
    echo 'Already migrated; nothing to do.'
    exit 0
  fi
  if [ ! -f /vol/PG_VERSION ]; then
    echo 'No cluster at volume root (expected old layout). Aborting.' >&2
    ls -la /vol >&2
    exit 1
  fi
  mkdir -p /vol/${postgres_version}/docker
  for path in /vol/* /vol/.[!.]* /vol/..?*; do
    [ -e \"\$path\" ] || continue
    [ \"\$(basename \"\$path\")\" = '${postgres_version}' ] && continue
    mv \"\$path\" /vol/${postgres_version}/docker/
  done
  echo 'Moved cluster into ${postgres_version}/docker/'
  ls -la /vol/${postgres_version}/docker/
"

echo "Done. Start the project again with: ${compose[*]} up -d"
