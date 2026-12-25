"""Web application: upload page and report page (thin first version).

Usage:
    python -m defect_detection.web

The analysis runs inside the request. Background jobs, storage, rule
checks and explanations are the next steps (docs/status.md).
"""

import os
from functools import lru_cache
from pathlib import Path

import joblib
from fastapi import FastAPI, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from defect_detection.loader import MAX_UPLOAD, BadUpload, load_upload
from defect_detection.model import TrainedModel
from defect_detection.pipeline import analyse

MODEL_FILE = Path(os.environ.get("DEFECT_MODEL", "models/forest.joblib"))
SHOWN = 100

# The built-in API pages load scripts from another site, so they are off (NFR-05)
app = FastAPI(title="Java Defect Detection", docs_url=None, redoc_url=None)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


@lru_cache
def get_model() -> TrainedModel | None:
    # joblib files can run code when loaded: only the project's own file is used
    return joblib.load(MODEL_FILE) if MODEL_FILE.exists() else None


def upload_page(request: Request, error: str = "", status: int = 200) -> HTMLResponse:
    return templates.TemplateResponse(request, "upload.html", {"error": error}, status_code=status)


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return upload_page(request)


@app.post("/analyses", response_class=HTMLResponse)
def create_analysis(request: Request, file: UploadFile) -> HTMLResponse:
    model = get_model()
    if model is None:
        return upload_page(request, "The model is missing. Run: python -m poc.train_model", 503)
    try:
        files = load_upload(file.filename or "", file.file.read(MAX_UPLOAD + 1))
    except BadUpload as error:
        return upload_page(request, str(error), 400)
    report = analyse(files, model)
    return templates.TemplateResponse(request, "report.html", {
        "name": file.filename, "report": report, "shown": report.findings[:SHOWN], "threshold": model.threshold})


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)  # only this computer (NFR-05)


if __name__ == "__main__":
    main()
