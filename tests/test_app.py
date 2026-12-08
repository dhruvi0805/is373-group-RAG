from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from app.settings import Settings


def make_client(tmp_path):
    settings = Settings(database=tmp_path / "test.sqlite3", host="testserver")
    return TestClient(create_app(settings)), settings


def add_entry(settings, title, status):
    with db.connect(settings.database) as connection:
        connection.execute(
            "INSERT OR IGNORE INTO sources (id, title, url) VALUES ('S01', 'Guide', 'https://example.test')"
        )
        connection.execute(
            "INSERT OR IGNORE INTO sections (id, source_id, heading, anchor_url, body, text_hash)"
            " VALUES (1, 'S01', 'Issue to PR', 'https://example.test#3', 'text', 'h')"
        )
        connection.execute(
            "INSERT INTO entries (section_id, kind, title, what, status) VALUES (1, 'command', ?, 'saves changes', ?)",
            (title, status),
        )


def test_health(tmp_path):
    client, _ = make_client(tmp_path)
    assert client.get("/health").json() == {"status": "ok"}


def test_home_shows_only_approved_entries(tmp_path):
    client, settings = make_client(tmp_path)
    add_entry(settings, "git commit -m", "approved")
    add_entry(settings, "git push --force", "draft")
    add_entry(settings, "rm -rf", "rejected")
    page = client.get("/browse").text
    assert "git commit -m" in page
    assert "git push --force" not in page
    assert "rm -rf" not in page
    assert "https://example.test#3" in page


def test_status_must_be_known(tmp_path):
    import sqlite3

    import pytest

    _, settings = make_client(tmp_path)
    with pytest.raises(sqlite3.IntegrityError):
        add_entry(settings, "x", "published")


def test_how_it_works_and_styles_load(tmp_path):
    client, _ = make_client(tmp_path)
    assert "Can you trust an answer?" in client.get("/how-it-works").text
    css = client.get("/static/site.css")
    assert css.status_code == 200 and "Source Serif" in css.text
    assert (
        client.get("/static/fonts/source-sans-3-latin-400-normal.woff2").status_code
        == 200
    )
    assert client.get("/static/chat.js").status_code == 200


def test_passage_filter_escapes_and_formats():
    from app.main import passage

    out = str(passage("**Bold** run `git push` <script> ([GitHub Docs][1])"))
    assert "<strong>Bold</strong>" in out and "<code>git push</code>" in out
    assert "<script>" not in out and "GitHub Docs" not in out


def test_review_date_and_name_filters():
    from app.main import day, person

    assert day("2026-12-03T17:02:11+00:00") == "Dec 3"
    assert day(None) == "" and person("bridget") == "Bridget"


def test_css_and_js_urls_change_when_the_files_change(tmp_path):
    client, _ = make_client(tmp_path)
    page = client.get("/").text
    assert "/static/site.css?v=" in page and "/static/chat.js?v=" in page
