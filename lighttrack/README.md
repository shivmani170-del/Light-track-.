# LightTrack

LightTrack is a Flask app for reporting and managing streetlight faults. It includes a citizen reporting portal, complaint tracking, and an administrator dashboard.

## Deploy on Render

1. Extract this ZIP and push the project folder to a GitHub repository.
2. In Render, choose **New + → Blueprint**, connect the repository, and deploy `render.yaml`.
3. The blueprint provisions a small persistent disk at `/var/data`. The SQLite database and uploaded photos are stored there.
4. After the first deploy, open the service's **Environment** page and copy the generated `LIGHTTRACK_ADMIN_PASSWORD` value. Sign in at `/admin/login` with username `Fig` (or your configured `LIGHTTRACK_ADMIN_USERNAME`) and that password. Change it from the dashboard after signing in.

The Blueprint uses Render's Starter web service plan because persistent disks are required to retain SQLite records and uploaded photos across deploys. If you choose another plan, make sure it supports the disk definition in `render.yaml`. The initial production database is created automatically and starts empty. Render generates a private Flask session key and administrator password.

## Run locally

Requires Python 3.10 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. Local development seeds example reports. To start with an empty database, set `LIGHTTRACK_SEED_SAMPLE_DATA=false` before running.

For a public deployment, set `LIGHTTRACK_SECRET_KEY` and `LIGHTTRACK_ADMIN_PASSWORD` to private values. Optional environment settings:

| Variable | Purpose | Default |
| --- | --- | --- |
| `LIGHTTRACK_SECRET_KEY` | Flask session signing key | Development-only value |
| `LIGHTTRACK_ADMIN_PASSWORD` | Password for the initial administrator | Pre-hashed local development default |
| `LIGHTTRACK_ADMIN_PASSWORD_HASH` | Pre-hashed password for the initial administrator | Optional (overrides `LIGHTTRACK_ADMIN_PASSWORD`) |
| `LIGHTTRACK_ADMIN_NAME` | Initial administrator display name | `Shivmani Santosh` |
| `LIGHTTRACK_ADMIN_USERNAME` | Initial administrator username | `Fig` |
| `LIGHTTRACK_ADMIN_EMAIL` | Initial administrator email | `admin@lighttrack.gov` |
| `LIGHTTRACK_DATA_DIR` | Root folder for database and uploads | Project folder |
| `LIGHTTRACK_SEED_SAMPLE_DATA` | Seed sample complaints locally | `true` |

The initial administrator is created only when the database has no administrator record. Changing the environment password later does not reset an existing account password.

## Routes

- Citizen portal: `/`
- Submit a report: `/report`
- Track a complaint: `/track`
- Administrator login: `/admin/login`
- Health check: `/healthz`
