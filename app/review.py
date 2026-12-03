"""Review queue (#7): reviewers approve, edit or reject AI drafts.

Nothing a reviewer has not approved is ever shown on the public pages.
"""

from datetime import datetime, timezone

from fastapi import Form, Request
from fastapi.responses import RedirectResponse

from app import auth, db

LIMITS = {"title": 200, "what": 1000, "why": 1000, "related": 300}


def add_review_routes(app, settings, templates):
    def reviewer(request: Request):
        return auth.read_cookie(request.cookies.get(auth.COOKIE), settings.secret)

    def page(request, name, context, status=200):
        context = {"reviewer": reviewer(request), **context}
        return templates.TemplateResponse(request, name, context, status_code=status)

    @app.get("/login")
    def login_form(request: Request):
        return page(request, "login.html", {"error": None, "page": "login"})

    @app.post("/login")
    def login(request: Request, username: str = Form(""), password: str = Form("")):
        with db.connect(settings.database) as connection:
            row = connection.execute(
                "SELECT password_hash FROM reviewers WHERE username = ?",
                (username.strip(),),
            ).fetchone()
        if not row or not auth.check_password(password, row["password_hash"]):
            error = "That username and password don't match a reviewer."
            return page(request, "login.html", {"error": error}, status=401)
        response = RedirectResponse("/review", status_code=303)
        response.set_cookie(
            auth.COOKIE,
            auth.make_cookie(username.strip(), settings.secret),
            max_age=auth.LIFETIME,
            httponly=True,
            samesite="strict",
            secure=settings.host != "localhost" and settings.host != "testserver",
        )
        return response

    @app.post("/logout")
    def logout():
        response = RedirectResponse("/", status_code=303)
        response.delete_cookie(auth.COOKIE)
        return response

    @app.get("/review")
    def queue(request: Request):
        if not reviewer(request):
            return RedirectResponse("/login", status_code=303)
        with db.connect(settings.database) as connection:
            drafts = connection.execute("""
                SELECT e.*, s.heading, s.body, s.anchor_url, s.source_id
                FROM entries e JOIN sections s ON s.id = e.section_id
                WHERE e.status = 'draft' ORDER BY e.id
                """).fetchall()
            counts = dict(
                connection.execute(
                    "SELECT status, COUNT(*) FROM entries GROUP BY status"
                ).fetchall()
            )
        return page(
            request,
            "review.html",
            {"drafts": drafts, "counts": counts, "page": "review"},
        )

    @app.post("/review/{entry_id}")
    def decide(
        request: Request,
        entry_id: int,
        action: str = Form(""),
        title: str = Form(""),
        what: str = Form(""),
        why: str = Form(""),
        related: str = Form(""),
    ):
        name = reviewer(request)
        if not name:
            return RedirectResponse("/login", status_code=303)
        fields = {
            "title": title.strip(),
            "what": what.strip(),
            "why": why.strip(),
            "related": related.strip(),
        }
        problem = None
        if action not in ("approve", "reject"):
            problem = "Choose Approve or Reject."
        elif action == "approve" and not (fields["title"] and fields["what"]):
            problem = "An approved entry needs a title and a description."
        elif any(len(fields[key]) > limit for key, limit in LIMITS.items()):
            problem = "One of the fields is too long."
        with db.connect(settings.database) as connection:
            row = connection.execute(
                "SELECT status FROM entries WHERE id = ?", (entry_id,)
            ).fetchone()
            if row is None:
                return page(
                    request,
                    "message.html",
                    {"message": "That entry doesn't exist."},
                    404,
                )
            if row["status"] != "draft":
                message = "That entry was already reviewed."
                return page(request, "message.html", {"message": message}, 409)
            if problem:
                return page(request, "message.html", {"message": problem}, 400)
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            if action == "approve":
                # The reviewer's edited text is what gets published (story 4).
                connection.execute(
                    """
                    UPDATE entries SET title = ?, what = ?, why = ?, related = ?,
                        status = 'approved', reviewed_by = ?, reviewed_at = ?
                    WHERE id = ?
                    """,
                    (*fields.values(), name, now, entry_id),
                )
            else:
                connection.execute(
                    """
                    UPDATE entries SET status = 'rejected', reviewed_by = ?,
                        reviewed_at = ? WHERE id = ?
                    """,
                    (name, now, entry_id),
                )
        return RedirectResponse("/review", status_code=303)
