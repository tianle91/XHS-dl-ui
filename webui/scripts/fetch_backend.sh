#!/bin/sh
set -eu

repository=https://github.com/JoeanAmier/XHS-Downloader.git
revision=dfad51b3d1aac55866802007544f9390ad21553f
root=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
backend="$root/.backend"

if ! mkdir "$backend" 2>/dev/null; then
    if [ "$(git -C "$backend" rev-parse --verify HEAD 2>/dev/null || true)" = "$revision" ]; then
        exit 0
    fi
    printf 'Could not create %s. If it contains an older backend, move it aside and retry.\n' "$backend" >&2
    exit 1
fi

trap 'rm -rf -- "$backend"' EXIT
trap 'exit 1' HUP INT TERM
git -C "$backend" init --quiet
git -C "$backend" fetch --quiet --depth=1 --no-tags "$repository" "$revision"
git -C "$backend" checkout --quiet --detach FETCH_HEAD
trap - EXIT HUP INT TERM
