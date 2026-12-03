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

## Run the checks
```bash
python -m pytest -q
python -m ruff check .
```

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
