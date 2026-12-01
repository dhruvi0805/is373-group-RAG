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
    page = client.get("/").text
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
