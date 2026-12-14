# Deployment Guide

Nexus CCRM ships as a Docker web service and can be deployed to Render as a
web service plus managed PostgreSQL database.

## One-click Render deployment

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/UnicornTemple/CCRM)

Render reads `render.yaml` from the repository root and provisions:

- a Docker web service (`nexus-ccrm`)
- a PostgreSQL database (`nexus-ccrm-db`)
- generated JWT secret, demo seed, scheduler and production environment
- health checks against `/healthz`

The service exposes a public HTTPS URL after the first successful build.

## Manual Render setup

1. Create a Render account and connect GitHub.
2. Choose **New → Blueprint** and select `UnicornTemple/CCRM`.
3. Apply the detected `render.yaml` blueprint.
4. Wait for the database and web service to reach **Live**.
5. Open the service URL and sign in with the demo accounts.

## Verify that it is deployed, not just pushed

A GitHub push only updates the repository. A deployment updates the running
service. The application exposes a public build fingerprint so the owner can
verify exactly what is live.

```bash
# 1. Latest commit in the repository
git rev-parse HEAD

# 2. Commit and environment reported by the live service
curl -s https://<service-url>/api/deployment

# 3. Basic health and database readiness
curl -s https://<service-url>/healthz
curl -s https://<service-url>/readyz
```

`GET /api/deployment` returns:

```json
{
  "service": "Nexus CCRM",
  "version": "1.3.4",
  "environment": "production",
  "provider": "render",
  "commit": "<git sha>",
  "commit_short": "<7-char sha>",
  "branch": "main",
  "deployed": true,
  "database": "postgresql",
  "started_at": "...",
  "server_time": "..."
}
```

If `commit` matches the latest `git rev-parse HEAD`, the deployed instance is
running that commit. If the repository has a newer commit than the live
service, the new code is pushed but not deployed yet.

The sidebar also displays `v<version> · <commit>` after login. A local run
shows `v<version> · local`, while a hosted deployment shows the commit that is
actually serving requests.

The Render dashboard is the authoritative deployment view:

- **Live** means the current deploy is serving traffic.
- **Deploying / Build in progress** means the push has been received but the
  new version is not live yet.
- **Deploy failed** means the latest commit is not running; the previous
  successful deploy may still be serving traffic.
- **Events / Logs** show the build, health checks and restarts.

## Production notes

- Set a custom domain in Render if required.
- Render injects `RENDER_GIT_COMMIT`, `RENDER_GIT_BRANCH` and `RENDER=true`;
  the application reads them automatically.
- `DATABASE_URL` is normalized to the installed `psycopg` 3 driver.
- Free Render services may sleep after inactivity; the first request can be
  slower.
- Replace demo mode and demo credentials before a real production rollout.
