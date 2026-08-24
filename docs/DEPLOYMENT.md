# PropWise Deployment

Current recommended home:

```text
FastAPI backend: Docker web service
Database: Supabase Postgres/PostGIS
Admin review facts: Supabase review_facts / review_events
```

## Required Environment Variables

```text
REVIEW_STORE_BACKEND=postgres
SUPABASE_URL=https://adnmunthjeitaqdmfqbz.supabase.co
SUPABASE_DB_URL=<Supabase pooler URI>
ADMIN_USERNAME=propwise
ADMIN_PASSWORD=<strong password>
```

Use the Supabase Session pooler or Transaction pooler URI, not the direct IPv6-only host.

## Render Blueprint

This repo includes:

```text
render.yaml
Dockerfile
```

The web service builds the Dockerfile and runs:

```text
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

## Security

- `/admin/review` uses Basic Auth when `ADMIN_USERNAME` and `ADMIN_PASSWORD` are set.
- Public Design Master remains unchanged.
- Do not deploy with `.env` committed.
- Set `SUPABASE_DB_URL` and `ADMIN_PASSWORD` as platform secrets.

## Manual Render Setup

If the GitHub/Render integration is not connected yet:

1. Create a new Render Web Service.
2. Choose Docker.
3. Use the project root that contains `Dockerfile` and `render.yaml`.
4. Set the environment variables listed above.
5. Health check path: `/health`.

Until a Git repository is connected, use the deployment archive generated in the workspace:

```text
PropWise_deploy_render_*.zip
```

## Health Check

```text
/health
```

Expected response:

```json
{"status":"ok","version":"0.3.0"}
```
