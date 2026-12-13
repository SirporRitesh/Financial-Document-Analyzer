# One image for the whole app: FastAPI serves /api and the built web app.

FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 \
    DATABASE_URL=sqlite:////srv/data/fintrack.db
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY --from=web /web/dist /srv/frontend/dist
# The only writable directory, for the SQLite default.
RUN useradd --system app && install -d -o app /srv/data
USER app
EXPOSE 8000
# Startup applies the Alembic migrations and adds any missing demo reports, and on
# failure logs the error type only (the CLI tools would print the database URL).
# No access log: it records request URLs. The platform's proxy is the only way in,
# so its X-Forwarded-Proto is trusted; see CLIENT_IP_HEADER for the caller's address.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
