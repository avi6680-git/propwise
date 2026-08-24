# Supabase Setup

Project URL:

```text
https://adnmunthjeitaqdmfqbz.supabase.co
```

Project ref:

```text
adnmunthjeitaqdmfqbz
```

## Safety

- Do not commit `.env`.
- Do not paste the database password or `service_role` key into source files.
- The publishable/anon key can be used by a client, but keep it in `.env` for now until the deployment model is decided.

## Install Supabase CLI on Windows

If `supabase --version` is not recognized, install the CLI with one of:

```powershell
winget install Supabase.CLI
```

or:

```powershell
scoop install supabase
```

Restart PowerShell after installation.

## Link This Repo To The Remote Project

From the project root:

```powershell
supabase login
supabase link --project-ref adnmunthjeitaqdmfqbz
```

`supabase init` is not needed anymore because this repo already contains `supabase/config.toml`.

## Push Schema To Supabase

After login/link:

```powershell
supabase db push
```

This applies:

```text
supabase/migrations/20260824000000_initial_propwise_schema.sql
```

The migration creates the initial PropWise Postgres/PostGIS schema for addresses, parcels, properties, planning plans, urban-renewal projects, evidence, claims, market observations, scores, and watchlists.

## What Runs Where

Current runtime:

```text
FastAPI app: http://127.0.0.1:8000
Admin review: http://127.0.0.1:8000/admin/review
```

Supabase is the data backend, not the FastAPI hosting target. The app can keep running locally while Supabase stores durable data.

## Enable Supabase For Review Facts

By default, review facts remain in local JSON files:

```text
REVIEW_STORE_BACKEND=json
```

After `supabase db push`, switch to Postgres/Supabase by setting `.env`:

```text
REVIEW_STORE_BACKEND=postgres
SUPABASE_DB_URL=postgresql://postgres:<YOUR-PASSWORD>@db.adnmunthjeitaqdmfqbz.supabase.co:5432/postgres
```

Do not commit `.env`.

The Postgres-backed review store uses:

```text
review_facts
review_events
```

This stores verified facts, machine candidates, deletes, edits, and review events with full JSON payloads and audit trail.

You can create the local `.env` without pasting the password into chat:

```powershell
.\tools\connect_supabase_review_store.ps1
```

If the direct database hostname resolves only to IPv6, use Supabase's pooler URI instead:

```text
Dashboard > Connect > Connection string > Transaction pooler or Session pooler
```

Paste the full pooler URI into the script when it asks for:

```text
Full Supabase DB URI / pooler URI (optional)
```

Then restart the local FastAPI server.
