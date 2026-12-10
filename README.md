# Crosstalk

Detects AI agents that are meant to be isolated communicating through
shared storage. Sheridan College capstone, Kentucky Fried Coders.

## Setup
Requires Python 3.15.

```bash
git clone https://github.com/Piraimat88/CrossTalk.git
cd CrossTalk
python3.15 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -r requirements-dev.txt
```

## Presentation demo
One command, one terminal. Do the setup above and run `npm install --prefix crosstalk/ui` once, then from the repo root with the venv active:
```bash
python -m demos.present
```
It **deletes the existing demo data**, starts the API and the UI, opens http://localhost:5173, and waits for you to press Enter before running the live demo. Press Ctrl+C to stop everything.

| Option | What it does |
| --- | --- |
| `--pause 6` | Seconds between demo steps (default 4) |
| `--no-browser` | Don't open the browser |
| `--no-reset` | Keep the existing data |
| `--seed` | Fallback: show made-up seed data instead of running the live demo |

Server output goes to `data/logs/present_api.log` and `data/logs/present_ui.log`.

## Run the checks
```bash
python -m pytest -q
python -m ruff check .
```

## Run the API
The API server for the Analyst Interface. It only reads the database (see the demo data below to fill it).
```bash
python -m uvicorn crosstalk.api.main:app --port 8000
```
Then open http://localhost:8000/api/health (it should show `{"status":"ok"}`) or the interactive docs at http://localhost:8000/docs.
Set `CROSSTALK_DB_PATH` to use a different database file (default `data/db/crossTalk.db`).

## Run the UI
The Analyst Interface (React, in `crosstalk/ui`). Start the API first, then the UI:
```bash
python -m crosstalk.database.seed_demo            # once, if the database is empty
python -m uvicorn crosstalk.api.main:app --port 8000
cd crosstalk/ui
npm install                                       # first time only
npm run dev                                       # http://localhost:5173
```
Every page reads from the API at `VITE_API_URL` (default `http://localhost:8000`, see
`crosstalk/ui/.env.example`). If the API is not running the pages show an error with a Retry button.

## Contributing
Work on a branch and open a pull request into main.
CI must pass before a pull request can be merged.

## Demo data
Fills the database with made-up agents, events and cases for the UI and API:
```bash
python -m crosstalk.database.seed_demo            # empty database only
python -m crosstalk.database.seed_demo --reset    # delete the database and data/evidence/, then refill
```

The UI's mock data is generated from that database. After reseeding, regenerate it with:
```bash
python scripts/gen_mock_data.py                   # rewrites crosstalk/ui/src/data/mockData.js
```
