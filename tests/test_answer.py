"""Grounded chat answers (#22): cite passages, label as AI, refuse when uncovered."""

from fastapi.testclient import TestClient

from app import answer, db, search
from app.main import create_app
from app.settings import Settings

SECTIONS = [
    (
        "Issue Branch Pull Request",
        "Make a branch for every issue. Put the issue number in your commit message"
        " with git commit -m so the commit links to its issue.",
    ),
    (
        "Docker basics",
        "Run docker compose up -d to start the containers in the background.",
    ),
]


def make(tmp_path, answerer):
    settings = Settings(database=tmp_path / "a.sqlite3", host="testserver")
    app = create_app(
        settings, embedder=search.HashEmbedder(), answerer=answerer, warm=False
    )
    with db.connect(settings.database) as connection:
        connection.execute(
            "INSERT INTO sources (id, title, url) VALUES ('S01', 'Guide', 'https://example.test')"
        )
        for n, (heading, body) in enumerate(SECTIONS, 1):
            connection.execute(
                "INSERT INTO sections (source_id, heading, anchor_url, body, text_hash)"
                " VALUES ('S01', ?, ?, ?, 'h')",
                (heading, f"https://example.test#{n}", body),
            )
    return TestClient(app)


def test_answer_is_cited_labeled_and_links_its_source(tmp_path):
    seen = []

    def fake(messages):
        seen.append(messages)
        return "Put the issue number in the message with `git commit -m`. [1]"

    page = make(tmp_path, fake).get("/ask", params={"q": "link commit to issue"}).text
    assert "Written by AI, not reviewed" in page
    assert "<code>git commit -m</code>" in page
    assert 'data-cite="1"' in page
    assert "https://example.test#1" in page  # the cited passage opens on GitHub
    # The model only ever sees the retrieved passages, numbered.
    assert "[1] S01, Issue Branch Pull Request" in seen[0][1]["content"]


def test_uncovered_question_never_calls_the_model(tmp_path):
    calls = []
    page = make(tmp_path, lambda m: calls.append(m) or "x [1]").get(
        "/ask", params={"q": "university grading policy for chemistry"}
    )
    assert calls == []  # no passage cleared the floor
    assert search.NO_MATCH in page.text


def test_model_saying_not_covered_shows_no_match(tmp_path):
    page = make(tmp_path, lambda m: answer.NOT_COVERED).get(
        "/ask", params={"q": "docker compose background"}
    )
    assert search.NO_MATCH in page.text and "Written by AI" not in page.text


def test_model_failure_keeps_the_sources(tmp_path):
    def broken(messages):
        raise RuntimeError("quota")

    page = make(tmp_path, broken).get("/ask", params={"q": "docker compose"}).text
    assert "write an answer right now" in page
    assert "https://example.test#2" in page


def test_render_escapes_html_and_drops_unknown_citations():
    html = str(answer.render("<script>x</script> fine [1] bad [7]", 2))
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert 'data-cite="1"' in html and "7" not in html


def test_section_vectors_are_stored_once_and_reused(tmp_path):
    client = make(tmp_path, lambda m: "Use `docker compose up -d`. [1]")
    client.get("/ask", params={"q": "docker compose background containers"})
    with db.connect(tmp_path / "a.sqlite3") as connection:
        stored = connection.execute(
            "SELECT COUNT(*) FROM section_embeddings"
        ).fetchone()
    assert stored[0] == len(SECTIONS)  # embedded and kept in SQLite (sqlite-vec)
