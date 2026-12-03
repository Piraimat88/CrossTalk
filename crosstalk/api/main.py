# CrossTalk API server for the Analyst Interface (the React UI in crosstalk/ui).
# Start it from the project root with:
#     python -m uvicorn crosstalk.api.main:app --port 8000

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# The address of the UI's dev server (Vite).
UI_ORIGINS = ["http://localhost:5173"]

app = FastAPI(title="CrossTalk API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=UI_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}
