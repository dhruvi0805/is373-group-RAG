"""IS373 Course Reference web app."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates

from app import db
from app.review import add_review_routes
from app.settings import Settings

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.load()
    if settings.host not in ("localhost", "testserver") and (
        settings.secret == "local-only-secret"
    ):
        raise RuntimeError("Set APP_SECRET in .env before running on a server.")
    db.initialize(settings.database)
    app = FastAPI(title="IS373 Course Reference", docs_url=None, redoc_url=None)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    def home(request: Request):
        with db.connect(settings.database) as connection:
            entries = db.approved_entries(connection)
        return TEMPLATES.TemplateResponse(request, "home.html", {"entries": entries})

    add_review_routes(app, settings, TEMPLATES)
    return app
