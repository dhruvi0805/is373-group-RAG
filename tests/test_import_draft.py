import json

from app import db, drafter, importer

GUIDE = """# Guide

## 3. Issue → Branch → Pull Request

Make focused commits: `git commit -m "Add guide #12"`.

## 4. Avoid Stepping on Each Other’s Work

One owner per task.

[1]: https://example.test "ref"
"""


def connection(tmp_path):
    path = tmp_path / "i.sqlite3"
    db.initialize(path)
    return db.connect(path)


def test_sections_keep_heading_and_github_anchor(tmp_path):
    with connection(tmp_path) as c:
        report = importer.import_text(c, "S01", GUIDE)
        rows = c.execute("SELECT heading, anchor_url, body FROM sections").fetchall()
    assert report["added"] == [
        "3. Issue → Branch → Pull Request",
        "4. Avoid Stepping on Each Other’s Work",
    ]
    assert rows[0]["anchor_url"].endswith("#3-issue--branch--pull-request")
    assert "[1]:" not in rows[1]["body"]


def test_e7_reimport_unchanged_then_one_section_changed(tmp_path):
    with connection(tmp_path) as c:
        importer.import_text(c, "S01", GUIDE)
        c.execute(
            "INSERT INTO entries (section_id, kind, title, what, status)"
            " VALUES (1, 'command', 'git commit -m', 'saves', 'approved')"
        )
        again = importer.import_text(c, "S01", GUIDE)
        assert again == {"added": [], "changed": [], "unchanged": 2}
        edited = GUIDE.replace("Make focused commits", "Make small commits")
        third = importer.import_text(c, "S01", edited)
        assert third["changed"] == ["3. Issue → Branch → Pull Request"]
        assert third["unchanged"] == 1
        status = c.execute("SELECT status FROM entries").fetchone()["status"]
        assert status == "draft"  # back to review
        assert c.execute("SELECT COUNT(*) FROM sections").fetchone()[0] == 2


CHAPTER_A = """# Deploy

## Before you start

Run `docker compose config --quiet`.

## Summary

Deploying.
"""

CHAPTER_B = """# Operations

## Summary

Operating.

## Summary

Again, a second summary in the same file.
"""


def fake_fetch(pages):
    return lambda url: pages[url]


def test_source_with_several_files_keeps_each_section_separate(tmp_path):
    files = importer.SOURCES["S02"]["files"]
    pages = {files[0]["raw"]: CHAPTER_A, files[1]["raw"]: CHAPTER_B}
    pages[files[2]["raw"]] = "# Delivery\n\n## Summary\n\nDelivering.\n"
    with connection(tmp_path) as c:
        first = importer.import_source(c, "S02", fetch=fake_fetch(pages))
        assert len(first["added"]) == 5 and first["unchanged"] == 0
        links = [r[0] for r in c.execute("SELECT anchor_url FROM sections")]
        assert f"{files[1]['page']}#summary" in links
        assert f"{files[1]['page']}#summary-1" in links  # GitHub's anchor for a repeat
        assert f"{files[0]['page']}#summary" in links
        again = importer.import_source(c, "S02", fetch=fake_fetch(pages))
        assert again == {"added": [], "changed": [], "unchanged": 5}
        assert c.execute("SELECT COUNT(*) FROM sections").fetchone()[0] == 5


def test_every_source_lists_its_markdown_files():
    assert set(importer.SOURCES) == {"S01", "S02", "S03", "S04", "S05"}
    for source in importer.SOURCES.values():
        assert source["title"] and source["url"].startswith("https://")
        for file in source["files"]:
            assert file["raw"].startswith("https://raw.githubusercontent.com/")
            assert file["raw"].endswith(".md") and file["page"].startswith("https://")


def test_drafts_are_saved_as_drafts_and_bad_items_skipped(tmp_path):
    reply = json.dumps(
        {
            "entries": [
                {
                    "kind": "command",
                    "title": "git commit -m",
                    "what": "Saves",
                    "why": "Links issue",
                },
                {"kind": "command", "title": "", "what": "no title"},
                {"kind": "poem", "title": "x", "what": "y"},
            ]
        }
    )
    with connection(tmp_path) as c:
        importer.import_text(c, "S01", GUIDE)
        saved = drafter.draft_entries(c, complete=lambda h, b: reply)
        rows = c.execute("SELECT title, status, section_id FROM entries").fetchall()
        # Running again drafts nothing new: every section already has entries.
        assert drafter.draft_entries(c, complete=lambda h, b: reply) == 0
    assert saved == 2  # one good entry per section, the two bad ones skipped
    assert {r["status"] for r in rows} == {"draft"}


def test_malformed_model_reply_drafts_nothing(tmp_path):
    with connection(tmp_path) as c:
        importer.import_text(c, "S01", GUIDE)
        assert drafter.draft_entries(c, complete=lambda h, b: "not json") == 0


def test_reply_wrapped_in_prose_is_still_read(tmp_path):
    reply = 'Here you go:\n{"entries": [{"kind": "term", "title": "Fork", "what": "A copy"}]}\nDone.'
    with connection(tmp_path) as c:
        importer.import_text(c, "S01", GUIDE)
        assert drafter.draft_entries(c, complete=lambda h, b: reply) == 2


def test_failed_section_is_retried_once_then_skipped(tmp_path):
    calls, messages = [], []

    def flaky(heading, body):
        calls.append(heading)
        if heading.startswith("3."):
            raise drafter.DraftError("Groq 400: json_validate_failed")
        return (
            '{"entries": [{"kind": "term", "title": "Owner", "what": "One per task"}]}'
        )

    with connection(tmp_path) as c:
        importer.import_text(c, "S01", GUIDE)
        saved = drafter.draft_entries(c, complete=flaky, report=messages.append)
    assert saved == 1
    assert calls.count("3. Issue → Branch → Pull Request") == 2
    assert "json_validate_failed" in messages[0]


def test_old_database_is_upgraded_and_keeps_its_entries(tmp_path):
    import sqlite3

    path = tmp_path / "old.sqlite3"
    old = db.SCHEMA.replace(
        "UNIQUE (source_id, anchor_url) -- a source can have several files (#5)",
        "UNIQUE (source_id, heading)",
    )
    with sqlite3.connect(path) as raw:
        raw.executescript(old)
        raw.execute("INSERT INTO sources VALUES ('S01', 'Guide', 'https://g', NULL)")
        raw.execute(
            "INSERT INTO sections VALUES (7, 'S01', 'Setup', 'https://g#setup', 'x', 'h')"
        )
        raw.execute(
            "INSERT INTO entries (section_id, kind, title, what, status)"
            " VALUES (7, 'command', 'ls', 'lists', 'approved')"
        )
    db.initialize(path)
    db.initialize(path)  # running it again changes nothing
    with db.connect(path) as c:
        sql = c.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'sections'"
        ).fetchone()[0]
        assert "UNIQUE (source_id, anchor_url)" in sql
        assert len(db.approved_entries(c)) == 1
        assert c.execute("SELECT id FROM sections").fetchone()[0] == 7
        assert c.execute("PRAGMA foreign_key_check").fetchall() == []
