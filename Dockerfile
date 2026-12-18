FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
# INSTALL_DEV=1 (gesetzt in docker-compose.override.yml) installiert zusaetzlich
# pytest fuer die Entwicklung; das Produktions-Image bleibt ohne.
ARG INSTALL_DEV=0
RUN pip install --no-cache-dir -r requirements.txt \
    && if [ "$INSTALL_DEV" = "1" ]; then \
         pip install --no-cache-dir -r requirements-dev.txt; fi
COPY . .
