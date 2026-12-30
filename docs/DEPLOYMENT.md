# Production Deployment Guide

## 1. Prerequisites
- Docker & Docker Compose v2
- Domain name with TLS/HTTPS termination (e.g., Cloudflare, Caddy, or Certbot + Nginx)
- Google Gemini API key (`GEMINI_API_KEY`)

## 2. Environment Configuration
1. Copy `.env.example` to `.env`.
2. Generate a strong 64-character `SECRET_KEY`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Set `APP_ENV=production`, `DEBUG=false`, and configure strong `POSTGRES_PASSWORD`.
4. Set `CORS_ORIGINS` to your production frontend origin (e.g., `https://app.talentlens.example.com`).

## 3. Build and Start
```bash
docker compose up -d --build
```

## 4. Database Migrations
Run Alembic migrations inside the backend container:
```bash
docker compose exec backend alembic upgrade head
```

## 5. Health Checks
Verify `/health`:
```bash
curl http://localhost/health
```

## 6. Backups
Schedule daily `pg_dump` backups of `postgres_data` and snapshot `resume_storage` volume.
