# XHS-dl-ui

A self-hosted web UI for batch downloading XiaoHongShu and RedNote posts with [XHS-Downloader](https://github.com/JoeanAmier/XHS-Downloader). Choose filenames and media formats, track progress per link, and retry failed downloads. [MeTube](https://github.com/alexta69/metube) inspired the queue and hosting model.

## Docker Compose

Save this as `compose.yaml` in a new directory. The public image supports x64 and ARM64.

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

```sh
mkdir -p Downloads
docker compose up -d
```

Open [http://localhost:5557](http://localhost:5557). On Linux, `Downloads` must be writable by UID `1000` or GID `1000`. See [Docker configuration](docs/usage.md#docker-configuration) for named-volume upgrades and remote access.

## Run locally

From the repository root, with Git and [uv](https://docs.astral.sh/uv/) installed:

```sh
./scripts/fetch_backend.sh
uv venv --python 3.12
uv pip install -r .backend/requirements.txt
PYTHONPATH="$PWD/.backend" .venv/bin/python -m webui
```

See the [usage guide](docs/usage.md) for settings, cookie import, and the Apple Notes helper.

## Development

[Contributor instructions](AGENTS.md) · [Architecture](docs/architecture.md) · [Releases](https://github.com/tianle91/XHS-dl-ui/releases)

## License

[GPLv3](LICENSE). The XHS-Downloader engine by JoeanAmier uses the same license. Retain upstream notices and provide the [corresponding source](docs/architecture.md#building-and-publishing-images) when redistributing a prebuilt image.
