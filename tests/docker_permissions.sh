#!/bin/sh
# Run against a built image. Docker volumes provide Linux permissions on any host.
set -eu

image=${1:?Usage: tests/docker_permissions.sh IMAGE}
volume=$(docker volume create)
trap 'docker volume rm "$volume" >/dev/null' EXIT

run() {
    docker run --rm --mount "type=volume,source=$volume,target=/downloads" "$@"
}

# Model a Synology share created by root, including an existing work directory.
# A link outside the download tree must not have its ownership changed.
run --entrypoint sh "$image" -ec '
    mkdir /downloads/existing
    touch /downloads/existing/old.jpg
    chmod 0755 /downloads /downloads/existing
    ln -s /etc/passwd /downloads/outside
'

run "$image" sh -ec '
    test "$(id -u):$(id -g):$(id -G)" = "1000:1000:1000"
    test "$(stat -c %u:%g /downloads)" = "1000:1000"
    test "$(stat -c %u:%g /downloads/existing/old.jpg)" = "1000:1000"
    test "$(stat -c %u:%g /etc/passwd)" = "0:0"
    touch /downloads/existing/new.jpg
'

run -e PUID=1026 -e PGID=100 "$image" sh -ec '
    test "$(id -u):$(id -g):$(id -G)" = "1026:100:100"
    test "$(stat -c %u:%g /downloads/existing/new.jpg)" = "1026:100"
    touch /downloads/new.jpg
    test "$(stat -c %u:%g /downloads/new.jpg)" = "1026:100"
    python - <<PY
import asyncio
from tempfile import TemporaryDirectory
from pathlib import Path
from webui.app import BatchOptions, XHS

async def check_engine():
    with TemporaryDirectory() as directory:
        options = BatchOptions(links="placeholder")
        async with XHS(**options.engine_kwargs(Path(directory))):
            pass

asyncio.run(check_engine())
PY
'

run -e PUID=1027 -e PGID=100 -e XHS_WEBUI_DOWNLOAD_DIR=/downloads/custom "$image" sh -ec '
    test "$(stat -c %u:%g /downloads)" = "1026:100"
    test "$(stat -c %u:%g /downloads/custom)" = "1027:100"
    touch /downloads/custom/new.jpg
'

# DSM ACLs can grant write access while the mount root has another owner.
run --entrypoint sh "$image" -ec 'chown 0:100 /downloads; chmod 0775 /downloads'
run -e PUID=1026 -e PGID=100 -e CHOWN_DIRS=false "$image" sh -ec '
    test "$(stat -c %u:%g /downloads)" = "0:100"
    test "$(stat -c %u:%g /downloads/existing/old.jpg)" = "1026:100"
    touch /downloads/opt-out.jpg
'
run --user 1027:100 "$image" sh -ec '
    test "$(id -u):$(id -g)" = "1027:100"
    test "$(stat -c %u:%g /downloads)" = "0:100"
    touch /downloads/docker-user.jpg
'

# Some mounts refuse chown. The process must still drop privileges and report why.
output=$(docker run --rm -e PUID=1026 -e PGID=100 \
    --mount "type=volume,source=$volume,target=/downloads,readonly" "$image" id -u 2>&1)
printf '%s\n' "$output" | grep -F 'could not prepare /downloads for UID:GID 1026:100'
printf '%s\n' "$output" | grep -Fx '1026'
if output=$(run -e PUID=0 "$image" id -u 2>&1); then
    echo 'The container accepted a root PUID' >&2
    exit 1
fi
printf '%s\n' "$output" | grep -F 'PUID must be nonzero'
