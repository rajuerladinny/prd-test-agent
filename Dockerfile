FROM node:24-bookworm-slim AS ui
WORKDIR /build
COPY package*.json ./
RUN npm ci --ignore-scripts
COPY review review
COPY scripts/core.mjs scripts/core.d.mts scripts/specs.mjs scripts/specs.d.mts scripts/
RUN npm run build:ui

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY examples examples
COPY --from=ui /build/dist/review dist/review
USER 10001:10001
EXPOSE 4173
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:4173/health',timeout=3)"
CMD ["python","-m","uvicorn","backend.app:app","--host","0.0.0.0","--port","4173","--no-server-header"]
