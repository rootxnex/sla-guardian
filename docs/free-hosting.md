# Free hosting: SLA Guardian demo

## Recommended no-cost setup

```text
GitHub repository → Render Free Web Service → SLA Guardian (FastAPI + frontend)
                                               │
                                               └─ Supabase Free (PostgreSQL persistence)
```

The current repository serves the static frontend and the FastAPI API from one process, so **one Render Web Service** is enough. The supplied `render.yaml` configures that service.

## Important limitation

The hosted version is a **hackathon/demo deployment**, not durable production hosting yet:

- The Blueprint defaults to in-memory demo data (`PERSISTENCE_BACKEND=memory`). Enable PostgreSQL mode in Render environment settings after applying the migration and adding a valid `DATABASE_URL`.
- Demo authentication is intentionally not production authentication.
- Do not add Supabase service keys, database passwords, or any secret to GitHub or frontend files.

Configure production authentication/RLS before claiming production hosting.

## Deploy to Render

1. Commit and push this repository to GitHub.
2. Create an account at [Render](https://render.com/).
3. Select **New → Blueprint** and connect `rootxnex/sla-guardian`.
4. Render discovers [render.yaml](../render.yaml). Confirm the service and click **Apply**.
5. Wait for the build to finish. Render provides a public URL similar to:

   ```text
   https://sla-guardian.onrender.com
   ```

6. Open `/api/v1/health` at that domain to verify deployment.

## Environment values

The Blueprint contains no secrets. Keep these demo settings:

```text
PERSISTENCE_BACKEND=memory
SEED_DEMO_DATA=true
AUTH_REQUIRED=false
```

For durable Supabase-backed state, configure server-only values in Render's Environment settings—not in source control:

```text
DATABASE_URL=<Supabase PostgreSQL connection string>
SUPABASE_URL=<project URL>
SUPABASE_SECRET_KEY=<server-only key>
AUTH_REQUIRED=true
```

After applying the Supabase migration, set `PERSISTENCE_BACKEND=postgres` and redeploy. The adapter stores the full runtime lifecycle state atomically in PostgreSQL; verify this by creating a complaint, restarting the service, then retrieving the same complaint.

## Free-tier behavior

Render's free web service sleeps after 15 minutes without incoming traffic and may take about a minute on the next request. It also has an ephemeral filesystem, which is why local/in-memory data cannot survive restarts. This is acceptable for a judge demo, but not for an always-on customer system. [Render free deployment documentation](https://render.com/docs/free)

Supabase Free includes a 500 MB Postgres database, but inactive projects pause after one week; it is a suitable free development backend, not an SLA-backed production database. [Supabase pricing](https://supabase.com/pricing)

## Local fallback

If you only need a presentation on your laptop:

```bash
source .venv/bin/activate
uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8010
```

Then open `http://localhost:8010/`.
