"""IS373 Course Reference web app."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates

from app import db, search
from app.review import add_review_routes
from app.settings import Settings

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")


def create_app(settings: Settings | None = None, embedder=None) -> FastAPI:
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
        commands = [e for e in entries if e["kind"] == "command"]
        terms = [e for e in entries if e["kind"] == "term"]
        return TEMPLATES.TemplateResponse(
            request, "home.html", {"commands": commands, "terms": terms}
        )

    index = None

    @app.get("/search")
    def search_page(request: Request, q: str = ""):
        nonlocal index
        query = q.strip()
        context = {"q": query, "problem": None, "keyword": [], "vector": []}
        if not query:
            context["problem"] = "Type a command or a question to search."
        elif len(query) > search.MAX_QUERY:
            context["problem"] = "That search is too long. Try a shorter question."
        else:
            with db.connect(settings.database) as connection:
                entries = db.approved_entries(connection)
            if index is None:
                index = search.VectorIndex(embedder or search.default_embedder())
            context["keyword"] = search.keyword_search(entries, query)
            context["vector"] = index.search(entries, query)
        context["no_match"] = search.NO_MATCH
        status = 400 if context["problem"] else 200
        return TEMPLATES.TemplateResponse(
            request, "search.html", context, status_code=status
        )

    add_review_routes(app, settings, TEMPLATES)
    return app
