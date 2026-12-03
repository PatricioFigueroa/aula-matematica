FROM node:24-slim AS web
WORKDIR /src/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
COPY data/ ../data/
RUN npm run build

FROM python:3.12-slim
WORKDIR /src
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 ANONYMIZED_TELEMETRY=False
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY data/ data/
RUN python -m app.index
COPY --from=web /src/frontend/dist/ frontend/dist/
EXPOSE 8000
# shortcut: '*' confía en X-Forwarded-For; si Render no reescribe ese encabezado, un cliente puede falsear su IP y evadir el límite. Fijar la red del proxy si eso importa.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
