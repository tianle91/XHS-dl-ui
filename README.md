# XHS-dl-ui

A self-hosted batch downloader for XiaoHongShu and RedNote. Paste a list of links, choose file naming and media preferences, and follow each download in a status group with its own log. Files are saved on the host, one folder per link. You can retry failed links and skip links you already saved.

The UI runs the original [XHS-Downloader](https://github.com/JoeanAmier/XHS-Downloader) engine in the same process. The installer fetches the pinned [upstream revision](https://github.com/JoeanAmier/XHS-Downloader/commit/dfad51b3d1aac55866802007544f9390ad21553f) that the imported UI was developed against. [MeTube](https://github.com/alexta69/metube) inspired the queue and single-container hosting model.

## Docker Compose

For a new installation, save this as `compose.yaml` in a new directory on your Docker host. It uses the public GHCR image and saves downloads directly to `./Downloads`.

```yaml
services:
  xhs-dl-ui:
    image: "${XHS_IMAGE:-ghcr.io/tianle91/xhs-dl-ui:latest}"
    restart: unless-stopped
    ports:
      - "${XHS_BIND_HOST:-127.0.0.1}:${XHS_PORT:-5557}:5557"
    volumes:
      - "${XHS_DOWNLOADS:-./Downloads}:/downloads"

volumes:
  downloads:
```

From that directory, create the download folder and start the app.

```sh
mkdir -p Downloads
docker compose up -d
```

Compose uses `ghcr.io/tianle91/xhs-dl-ui:latest` by default. To pin a release, set `XHS_IMAGE=ghcr.io/tianle91/xhs-dl-ui:v0.1.2` in a `.env` file next to `compose.yaml`.

Open [http://localhost:5557](http://localhost:5557). Compose binds the port to loopback by default. Set `XHS_PORT` to change the host port or `XHS_BIND_HOST` to bind to another interface. For remote access, keep the default binding and put the UI behind an authenticated HTTPS reverse proxy or use a private tunnel. The app has no built-in sign-in.

### Download storage

The container saves files in `/downloads`. The new-install file binds that path to `./Downloads` on the host. On Linux, make that folder writable by UID `1000` or GID `1000`, the container's default user and group.

Existing named-volume deployments can upgrade in the same project directory with `docker compose pull` and `docker compose up -d`. The [release asset named `compose.yaml`](https://github.com/tianle91/XHS-dl-ui/releases/latest/download/compose.yaml) still defaults to the `downloads` named volume if you need a replacement file. You can also select that volume explicitly with `XHS_DOWNLOADS=downloads`.

To choose a different host folder, create it and set `XHS_DOWNLOADS` in `.env` next to your Compose file. Prefix relative host paths with `./` or use an absolute path.

```dotenv
XHS_DOWNLOADS=/srv/rednote/downloads
```

Run `docker compose up -d` to apply the mount.

If you already have downloads in the named volume, copy them out **before** switching the mount. With the original container in place, run `mkdir -p Downloads` followed by `docker compose cp xhs-dl-ui:/downloads/. ./Downloads/`. Then set `XHS_DOWNLOADS` and recreate the container. Use one instance per download directory. Files persist across restarts, and the active queue and logs are held in memory.

## Run locally

With Git and [uv](https://docs.astral.sh/uv/) installed, run from the repository root.

```sh
./scripts/fetch_backend.sh
uv venv --python 3.12
uv pip install -r .backend/requirements.txt
PYTHONPATH="$PWD/.backend" .venv/bin/python -m webui
```

Open [http://localhost:5557](http://localhost:5557). Files go to `./Downloads` by default. The [Web UI guide](docs/usage.md) covers settings, cookie import, retries, and the Apple Notes link helper.

## Development

The app lives in [`webui/`](webui/), setup and helper tools in [`scripts/`](scripts/),
verification in [`tests/`](tests/), and the guides and screenshots in [`docs/`](docs/).

```sh
PYTHONPATH="$PWD/.backend" .venv/bin/python -m unittest discover tests
.venv/bin/python tests/ui_harness.py  # macOS
```

The [architecture notes](docs/architecture.md) describe the engine integration. To update the engine, change the revision in [`fetch_backend.sh`](scripts/fetch_backend.sh), move the existing `.backend` checkout aside, and rerun local setup and the tests. Rebuild the Docker image to pick up the new revision.

To run an image built from your checkout, use a separate local image tag.

```sh
docker build -t xhs-dl-ui:local .
XHS_IMAGE=xhs-dl-ui:local docker compose up -d --pull never
```

Pushing a version tag publishes Linux `amd64` and `arm64` images to GHCR. The workflow attaches the named-volume `compose.yaml`, the host-folder `compose.host.yaml`, and the corresponding source archive to the GitHub release.

## License

XHS-dl-ui is licensed under the [GNU General Public License, version 3](LICENSE).
It uses the original [XHS-Downloader](https://github.com/JoeanAmier/XHS-Downloader)
engine by JoeanAmier under the same license. Retain upstream copyright and license
notices when redistributing the engine.

If you publish a prebuilt Docker image, make its corresponding source available
alongside the image. Include the app source for that release, the source for the
exact upstream engine revision, and the scripts used to build the image.
