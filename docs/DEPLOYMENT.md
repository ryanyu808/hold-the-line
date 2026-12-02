# Deployment handoff — Phase 4

## Current boundary

The production app is verified locally at `http://127.0.0.1:8501`. There is no hosted judge URL. GitHub authentication has been restored; the private source-only repository is `https://github.com/ryanyu808/hold-the-line`. The final audit records its verified commit and visibility. The original evidence repository is intentionally not connected to that remote because its history contains detailed derived observations.

Milan confirmed on the reply recorded November 30 that all supplied seasons and Cup games are permitted, including for training/validation. The one-season scope blocker is closed. The brief requires a hosted dashboard, which is the basis for showing derived findings and observed lineups; raw and event-level files remain private. See `DATA_SCOPE.md` for this interpretation. Hosting still needs an authorized account, private runtime provisioning and a verified URL. The last capability audit found hosting connectors disabled and no Docker engine; those operational checks must be revisited when hosting is authorized. No paid service has been provisioned. The user submits the competition form.

## Required private runtime

| File under `data/processed/2025-2026/` | Required? | Purpose |
|---|---|---|
| `atoms.parquet` | Yes | Lineups, scoring/time ledgers, contexts and starter classifications |
| `reserve_context.parquet` and `reserve_validation.json` | Required for named reserve evaluation | Estimated pace, regulation leverage and validation summary |
| `model_validation.json` | Optional | Diagnostic caption in the reserve-group view |
| `runtime-manifest.json` | Handoff only | Checksums and unapproved public-sharing state |

The prepared Parquet is approximately 8 MB and contains only accepted Regular Season-labeled observations. It remains detailed derived organizer data. Raw CSVs, full events, games, model snapshots, evidence dumps and the private archive are unnecessary for serving. Prepare a local private bundle with `python -m holdtheline.runtime .work/runtime-release`; the destination must be new. A regression check confirms it reproduces the full SAS/Fox evidence exactly. Preparation does not publish or authorize sharing.

## Minimal remaining actions

1. Use the declared 2025–26 Regular Season-labeled cohort for the current release. All supplied seasons and Cup games are permitted; expanding the displayed cohort is optional and requires renewed validation. Keep raw/event-level data private and limit the hosted interface to the competition's intended derived findings and lineup evidence.
2. Authorize an existing Python/Docker hosting account with private storage or a read-only mounted directory. Keep runtime provisioning separate from the source-only GitHub repository. The owner must approve any paid plan or charges.
3. Build the verified source commit using Python 3.12. The Dockerfile installs pinned dependencies, disables development mode and uses the host's `PORT`. Docker is unavailable locally, so the image build remains unverified.
4. Supply approved files privately under `/app/data/processed/2025-2026/`. Include both reserve files to enable the named substitute view. Do not interpret the intentional missing-data message as a working deployment.

```sh
docker build -t hold-the-line .
docker run --rm -p 8501:8501 \
  --mount type=bind,src=/private/runtime-release,dst=/app/data/processed,readonly \
  hold-the-line
```

5. Verify the actual HTTPS URL: page load; SAS/Fox +1.69 [0.44,3.06]; chart/CI values; context/opponent changes; overtime abstention; underlying units; refresh/reconnect; mobile view; and no exposed raw/static files. Record URL, host, commit, audience and date only after success. Add the verified URL before December 3, 2026, noon PST. No form is submitted automatically.

Persistent data must be under the host's configured mount path; disk services can require a paid plan. See [Render disks](https://render.com/docs/disks). Platform dependencies and secrets must match the app; keep secrets out of Git. See [Streamlit dependencies](https://docs.streamlit.io/deploy/concepts/dependencies) and [secret management](https://docs.streamlit.io/deploy/concepts/secrets).

Streamlit Community Cloud can deploy from GitHub, but a private source repo does not automatically provide omitted runtime files or authorize a public app. Configure approved data provisioning and audience explicitly. See [deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [sharing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app).

## Local failover

Run `python -m streamlit run dashboard/app.py` after installing the Python 3.12 environment and private data. Keep the latest deck/PDF and dataset on the presentation laptop. Static serving is explicitly disabled; there is no data-download endpoint. Secrets, environment files and private keys are ignored in Git and Docker. The host must provide access controls when required; this release has no built-in login.
