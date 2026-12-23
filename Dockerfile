FROM python:3.12-bookworm AS build

WORKDIR /app
COPY webui/scripts/fetch_backend.sh webui/scripts/fetch_backend.sh
RUN sh webui/scripts/fetch_backend.sh \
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
    XHS_WEBUI_DOWNLOAD_DIR=/downloads

WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY --from=build /app/.backend/source .backend/source
COPY --from=build /app/.backend/locale .backend/locale
COPY --from=build /app/.backend/static .backend/static
COPY LICENSE .
COPY webui webui

RUN useradd --uid 1000 --user-group --create-home downloader \
    && install -d -o downloader -g downloader /downloads /app/.backend/Volume
USER downloader
RUN python -c 'from webui.app import app'

EXPOSE 5557
CMD ["python", "-m", "webui"]
