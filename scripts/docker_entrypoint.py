"""Prepare Docker's writable directories and replace the entrypoint as non-root."""

import os
import subprocess
import sys
from pathlib import Path

APP_ROOT = Path("/app")
BACKEND_VOLUME = APP_ROOT / ".backend" / "Volume"
CODE_DIRS = (APP_ROOT / "scripts", APP_ROOT / "webui", APP_ROOT / ".backend", Path("/opt/venv"))


def configured_id(name: str) -> int:
    value = os.environ.get(name, "1000")
    if not value.isascii() or not value.isdecimal() or len(value) > 10:
        raise SystemExit(f"{name} must be a numeric ID below 4294967295")
    identity = int(value)
    if identity >= 2**32 - 1:
        raise SystemExit(f"{name} must be a numeric ID below 4294967295")
    return identity


def main() -> None:
    if os.getuid() == 0:
        uid, gid = configured_id("PUID"), configured_id("PGID")
        if uid == 0:
            raise SystemExit("PUID must be nonzero so the Web UI runs as a non-root user")
        chown_dirs = os.environ.get("CHOWN_DIRS", "true").lower()
        if chown_dirs not in {"true", "false"}:
            raise SystemExit("CHOWN_DIRS must be true or false")

        owner = f"{uid}:{gid}"
        # The engine creates its Temp directory here. This internal path
        # needs to be writable independently of the download mount settings.
        subprocess.run(["chown", "-hRP", owner, str(BACKEND_VOLUME)], check=True)
        if chown_dirs == "true":
            download_dir = APP_ROOT / (os.environ.get("XHS_WEBUI_DOWNLOAD_DIR") or "/downloads")
            try:
                download_dir = download_dir.resolve()
                if any(
                    download_dir.is_relative_to(code) or code.is_relative_to(download_dir)
                    for code in CODE_DIRS
                ):
                    raise ValueError("choose a dedicated download directory")
                download_dir.mkdir(parents=True, exist_ok=True)
                result = subprocess.run(
                    ["chown", "-hRP", "--preserve-root", owner, str(download_dir)]
                )
                if result.returncode != 0:
                    raise OSError("chown failed")
            except (OSError, ValueError) as exc:
                print(
                    f"Warning: could not prepare {download_dir} for UID:GID {owner}: {exc}. "
                    "Check the host folder's ownership, ACLs, and mount mode. "
                    "Set CHOWN_DIRS=false when managing permissions on the host.",
                    file=sys.stderr,
                )

        os.setgroups([])
        os.setgid(gid)
        os.setuid(uid)

    print(f"Starting XHS-DL UI as UID:GID {os.getuid()}:{os.getgid()}")
    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
