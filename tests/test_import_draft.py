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
