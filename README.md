# XHS-dl-ui

A self-hosted batch downloader for XiaoHongShu and RedNote. Paste a list of links, choose file naming and media preferences, and follow each download in a status group with its own log. Files are saved on the host, one folder per link. You can retry failed links and skip links you already saved.

The UI runs the original [XHS-Downloader](https://github.com/JoeanAmier/XHS-Downloader) engine in the same process. The installer fetches the pinned [upstream revision](https://github.com/JoeanAmier/XHS-Downloader/commit/dfad51b3d1aac55866802007544f9390ad21553f) that the imported UI was developed against. [MeTube](https://github.com/alexta69/metube) inspired the queue and single-container hosting model.

## Docker Compose

Download `compose.yaml` from the [latest release](https://github.com/tianle91/XHS-dl-ui/releases/latest) to your deployment host. You can also download it with an authenticated GitHub CLI.

```sh
gh release download --repo tianle91/XHS-dl-ui --pattern compose.yaml
```

The image is private. Sign in to GHCR with a GitHub account that can read the package and a [classic personal access token with `read:packages`](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry#authenticating-with-a-personal-access-token-classic). Enter the token at the password prompt.

```sh
docker login ghcr.io --username YOUR_GITHUB_USERNAME
docker compose pull
docker compose up -d
```

Compose uses `ghcr.io/tianle91/xhs-dl-ui:latest` by default. To pin a release, set `XHS_IMAGE=ghcr.io/tianle91/xhs-dl-ui:v0.1.0` in a `.env` file next to `compose.yaml`.

Open [http://localhost:5557](http://localhost:5557). Downloads persist in the `downloads` Docker volume at `/downloads` in the container. To copy them to your machine, run `mkdir -p Downloads` followed by `docker compose cp xhs-dl-ui:/downloads/. ./Downloads/`.

To write directly to a folder on the Docker host, create a folder writable by the account running the container and add a `compose.override.yaml` next to `compose.yaml`. Replace `1000:1000` with the host directory owner's numeric UID and GID.

```yaml
services:
  xhs-dl-ui:
    user: "1000:1000"
    volumes:
      - ./Downloads:/downloads
```

Compose binds the port to loopback by default. Set `XHS_PORT` to change the host port or `XHS_BIND_HOST` to bind to another interface. For remote access, keep the default binding and put the UI behind an authenticated HTTPS reverse proxy or use a private tunnel. The app has no built-in sign-in. Use one instance per download directory. Downloads persist across restarts, while the active queue and its logs are held in memory.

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

Pushing a version tag such as `v0.1.0` publishes Linux `amd64` and `arm64` images to GHCR. The workflow attaches `compose.yaml` and a corresponding source archive to the GitHub release.

## License

XHS-dl-ui is licensed under the [GNU General Public License, version 3](LICENSE).
It uses the original [XHS-Downloader](https://github.com/JoeanAmier/XHS-Downloader)
engine by JoeanAmier under the same license. Retain upstream copyright and license
notices when redistributing the engine.

If you publish a prebuilt Docker image, make its corresponding source available
alongside the image. Include the app source for that release, the source for the
exact upstream engine revision, and the scripts used to build the image.
