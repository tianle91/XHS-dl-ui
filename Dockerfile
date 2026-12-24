FROM python:3.12-bookworm AS build

WORKDIR /app
COPY scripts/fetch_backend.sh scripts/fetch_backend.sh
RUN sh scripts/fetch_backend.sh \
    && rm -rf .backend/.git \
    && python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r .backend/requirements.txt

FROM python:3.12-slim-bookworm

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app/.backend \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    XHS_WEBUI_HOST=0.0.0.0 \
    XHS_WEBUI_PORT=5557 \
    XHS_WEBUI_DOWNLOAD_DIR=/downloads \
    PUID=1000 \
    PGID=1000 \
    CHOWN_DIRS=true

WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY --from=build /app/.backend/source .backend/source
COPY --from=build /app/.backend/locale .backend/locale
COPY --from=build /app/.backend/static .backend/static
COPY LICENSE VERSION ./
COPY webui webui
COPY scripts/docker_entrypoint.py scripts/docker_entrypoint.py

# An explicit Docker user can create the engine's Temp dir without root setup.
RUN install -d -o 1000 -g 1000 /downloads \
    && install -d -m 1777 /app/.backend/Volume \
    && python -c 'from webui.app import app'

EXPOSE 5557
ENTRYPOINT ["python", "/app/scripts/docker_entrypoint.py"]
CMD ["python", "-m", "webui"]
