# Run the Chicago demo on your laptop

You’ll need **Git**, **Python 3.12**, and the two organizer-provided CSVs listed below. Anyone can read or clone the [public code repo](https://github.com/ryanyu808/hold-the-line).

### 1. Get the latest code

First time:

```sh
git clone https://github.com/ryanyu808/hold-the-line.git
cd hold-the-line
```

If you already cloned it, open a terminal in that folder and run `git switch main` followed by `git pull --ff-only origin main`. You only need to accept a collaborator invitation if you plan to push changes to the team repository.

### 2. Set up Python

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
```

**macOS (Terminal)**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m pip install --no-deps -e .
```

### 3. Add the data and start the dashboard

Create a `data/raw` folder inside the repo and copy these two files from the organizer’s drive into it. Keep the filenames as shown.

- `data/raw/2025-2026_combined_stats.csv`
- `data/raw/2024-2025_combined_stats.csv`

**Windows (PowerShell)**

```powershell
.\.venv\Scripts\python.exe -m holdtheline.build
.\.venv\Scripts\python.exe -m holdtheline.reserve_context
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8504
```

**macOS (Terminal)**

```sh
.venv/bin/python -m holdtheline.build
.venv/bin/python -m holdtheline.reserve_context
.venv/bin/python -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8504
```

Run both build commands the first time. If you already built the app for the Harper demo, restart Streamlit after pulling and reuse your existing processed data. Leave the terminal running while you practice. If the app only shows the reserve-group view, check that the reserve context command completed and restart Streamlit.

### 4. Check the demo

Open [http://127.0.0.1:8504](http://127.0.0.1:8504) in a fresh tab. In **Evaluate a substitute**, click **Reset demo** at the top right. Confirm **CHI → Isaac Okoro → Patrick Williams → All minutes**. This also restores the default period and opponent filters.

1. **All minutes** shows **28.6 lower** under **Team scoring margin** across **48 matched games**. That’s with Williams versus without, per 100 estimated possessions. The call is **Review lineups without Patrick Williams first**.
2. Find **Lineup examples** in **Comparison summary**. The four shared players line up across both columns. **Patrick Williams** and **Zach Collins** are bold in the last player row. Opposing fives are listed below. Collapse the panel before switching situations.
3. **Close game** shows the same coaching call across **35 matched games**.
4. **High stakes** shows **Unclear** across **30 matched games** and changes the call to **Keep both options open**. You can show the **−8.7** estimate and its range in **Comparison details** if asked. End on **High stakes**. To rehearse again, close any open panels and click **Reset demo**.

Practice what to say, when to click, and how to answer follow-ups. [75-second demo script](LIVE_DEMO.md) · [Judge Q&A practice sheet](../presentation/JUDGE_QA.md)
