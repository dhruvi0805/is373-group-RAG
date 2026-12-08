"""Cheetsheet: the IS373 course reference web app."""

import re
from datetime import datetime

from markupsafe import Markup, escape
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import answer as answers, auth, db, search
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


def day(value):
    """'2026-12-03T17:02:11+00:00' -> 'Dec 3'."""
    try:
        return datetime.fromisoformat(value).strftime("%b %-d")
    except (TypeError, ValueError):
        return ""


def person(value):
    return (value or "").strip().capitalize()


TEMPLATES.env.filters["passage"] = passage
TEMPLATES.env.filters["day"] = day
TEMPLATES.env.filters["person"] = person


def asset_version():
    """Short hash of the CSS and JS, added to their URLs so a deploy is never
    hidden behind a browser's cached copy of the old files."""
    import hashlib

    static = Path(__file__).parent / "static"
    digest = hashlib.sha256()
    for name in ("site.css", "chat.js", "interface.js", "code-grid/code-grid.js"):
        digest.update((static / name).read_bytes())
    return digest.hexdigest()[:10]


TEMPLATES.env.globals["v"] = asset_version()


def create_app(
    settings: Settings | None = None, embedder=None, answerer=None, warm=True
) -> FastAPI:
    settings = settings or Settings.load()
    answerer = answerer or answers.default_answerer()
    if settings.host not in ("localhost", "testserver") and (
        settings.secret == "local-only-secret"
    ):
        raise RuntimeError("Set APP_SECRET in .env before running on a server.")
    db.initialize(settings.database)
    app = FastAPI(
        title="Cheetsheet: IS373 course reference", docs_url=None, redoc_url=None
    )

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

    index = None

    def approved():
        with db.connect(settings.database) as connection:
            return db.approved_entries(connection)

    def counts(entries):
        return {
            "commands": sum(1 for e in entries if e["kind"] == "command"),
            "terms": sum(1 for e in entries if e["kind"] == "term"),
        }

    def vector_index():
        nonlocal index
        if index is None:
            index = search.VectorIndex(embedder or search.default_embedder())
        return index

    def stored_passages(query):
        """Section vectors stored in SQLite (sqlite-vec, #24). Embedding is done
        once per section and kept, so a question only embeds the question."""
        from app import vectors

        with db.connect(settings.database) as connection:
            vectors.embed_sections(connection, vector_index().embed)
            return vectors.retrieve(
                connection, vector_index().embed, query, top=answers.TOP
            )

    def passages_for(query, mode):
        if mode != "words":
            try:
                return stored_passages(query)
            except Exception:  # sqlite-vec unavailable: embed in memory instead
                pass
        with db.connect(settings.database) as connection:
            sections = db.all_sections(connection)
        return answers.retrieve(sections, query, mode, vector_index())

    def warm_up():
        """Load the model and embed any new sections at startup, in the
        background, so the first student question doesn't wait for it."""
        try:
            stored_passages("warm up")
        except Exception:
            pass

    if answerer and warm:
        import threading

        threading.Thread(target=warm_up, daemon=True).start()

    def reply(query, mode, entries):
        """One chat turn.

        With Groq set up: an AI answer written only from the top source passages,
        cited and labeled as not reviewed (#22). Always: the reviewed entries that
        match, with who checked them (plan, approach B).
        """
        turn = {
            "q": query,
            "mode": mode,
            "problem": None,
            "results": [],
            "passages": [],
            "answer": None,
        }
        if not query:
            turn["problem"] = "Type a command or a question to search."
            return turn
        if len(query) > search.MAX_QUERY:
            turn["problem"] = "That question is too long. Try a shorter one."
            return turn
        if mode == "words":
            turn["results"] = search.keyword_search(entries, query)
        else:
            turn["results"] = vector_index().search(entries, query)
        if answerer:
            passages = passages_for(query, mode)
            result = answers.answer(query, passages, answerer)
            turn["answer"] = result
            if result["covered"]:
                turn["passages"] = passages
        return turn

    def mode_of(value):
        return "words" if value == "words" else "meaning"

    @app.get("/")
    def home(request: Request, q: str = "", mode: str = "meaning"):
        entries = approved()
        query = q.strip()
        turns = [reply(query, mode_of(mode), entries)] if query else []
        return TEMPLATES.TemplateResponse(
            request,
            "chat.html",
            {
                "turns": turns,
                "mode": mode_of(mode),
                "counts": counts(entries),
                "no_match": search.NO_MATCH,
                "page": "ask",
                "reviewer": reviewer(request),
            },
        )

    @app.get("/ask")
    def ask(request: Request, q: str = "", mode: str = "meaning"):
        """The chat page calls this so a reply appears without a page reload."""
        turn = reply(q.strip(), mode_of(mode), approved())
        return TEMPLATES.TemplateResponse(
            request,
            "_turn.html",
            {"turn": turn, "no_match": search.NO_MATCH},
            status_code=400 if turn["problem"] else 200,
        )

    @app.get("/browse")
    def browse(request: Request):
        entries = approved()
        commands = [e for e in entries if e["kind"] == "command"]
        terms = [e for e in entries if e["kind"] == "term"]
        return TEMPLATES.TemplateResponse(
            request,
            "browse.html",
            {
                "commands": commands,
                "terms": terms,
                "counts": counts(entries),
                "page": "browse",
                "reviewer": reviewer(request),
            },
        )

    @app.get("/search")
    def search_page(request: Request, q: str = ""):
        """Both rankings side by side: the plan's keyword vs. vector comparison (E1, E2, E5)."""
        query = q.strip()
        context = {
            "q": query,
            "problem": None,
            "keyword": [],
            "vector": [],
            "page": "compare",
            "reviewer": reviewer(request),
        }
        if not query:
            context["problem"] = "Type a command or a question to search."
        elif len(query) > search.MAX_QUERY:
            context["problem"] = "That search is too long. Try a shorter question."
        else:
            entries = approved()
            context["keyword"] = search.keyword_search(entries, query)
            context["vector"] = vector_index().search(entries, query)
        context["no_match"] = search.NO_MATCH
        status = 400 if context["problem"] else 200
        return TEMPLATES.TemplateResponse(
            request, "search.html", context, status_code=status
        )

    add_review_routes(app, settings, TEMPLATES)
    return app
