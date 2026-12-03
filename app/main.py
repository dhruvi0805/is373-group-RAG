"""IS373 Course Reference web app."""

import re

from markupsafe import Markup, escape
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import auth, db, search
from app.review import add_review_routes
from app.settings import Settings

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")


def passage(text):
    """Show a source section's light Markdown (bold, code) without raw symbols."""
    safe = str(escape(text))
    safe = re.sub(r"\s*\(\[[^\]]+\]\[\d+\]\)", "", safe)  # ([GitHub Docs][1])
    safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
    safe = re.sub(r"`([^`]+)`", r"<code>\1</code>", safe)
    return Markup(safe)


TEMPLATES.env.filters["passage"] = passage


def create_app(settings: Settings | None = None, embedder=None) -> FastAPI:
    settings = settings or Settings.load()
    if settings.host not in ("localhost", "testserver") and (
        settings.secret == "local-only-secret"
    ):
        raise RuntimeError("Set APP_SECRET in .env before running on a server.")
    db.initialize(settings.database)
    app = FastAPI(title="IS373 Course Reference", docs_url=None, redoc_url=None)

    app.mount(
        "/static",
        StaticFiles(directory=Path(__file__).parent / "static"),
        name="static",
    )

    def reviewer(request):
        return auth.read_cookie(request.cookies.get(auth.COOKIE), settings.secret)

    @app.get("/how-it-works")
    def how(request: Request):
        return TEMPLATES.TemplateResponse(
            request, "how.html", {"page": "how", "reviewer": reviewer(request)}
        )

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
            request,
            "home.html",
            {
                "commands": commands,
                "terms": terms,
                "page": "home",
                "reviewer": reviewer(request),
            },
        )

    index = None

    @app.get("/search")
    def search_page(request: Request, q: str = ""):
        nonlocal index
        query = q.strip()
        context = {
            "q": query,
            "problem": None,
            "keyword": [],
            "vector": [],
            "reviewer": reviewer(request),
        }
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
