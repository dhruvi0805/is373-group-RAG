from fastapi.testclient import TestClient

from app import db, search
from app.main import create_app
from app.settings import Settings

ENTRIES = [
    (
        "command",
        "git commit -m",
        "Saves your staged changes with a message",
        "Links the commit to its issue",
        "",
        "approved",
    ),
    (
        "command",
        "git reset --soft HEAD~1",
        "Undoes the last commit but keeps the changes",
        "Fix a commit you made too early",
        "",
        "approved",
    ),
    (
        "term",
        "Traefik",
        "A reverse proxy that routes web traffic to Docker containers",
        "",
        "Docker, HTTPS",
        "approved",
    ),
    (
        "term",
        "Chunking",
        "Splitting a document into smaller sections for retrieval",
        "",
        "embeddings",
        "approved",
    ),
    ("command", "git push --force", "draft only", "", "", "draft"),
]


def client(tmp_path):
    settings = Settings(database=tmp_path / "s.sqlite3", host="testserver")
    app = create_app(settings, embedder=search.HashEmbedder())
    with db.connect(settings.database) as connection:
        connection.execute(
            "INSERT INTO sources (id, title, url) VALUES ('S01', 'Guide', 'https://example.test')"
        )
        connection.execute(
            "INSERT INTO sections (id, source_id, heading, anchor_url, body, text_hash)"
            " VALUES (1, 'S01', 'Issue to PR', 'https://example.test#3', 'x', 'h')"
        )
        for kind, title, what, why, related, status in ENTRIES:
            connection.execute(
                "INSERT INTO entries (section_id, kind, title, what, why, related, status)"
                " VALUES (1, ?, ?, ?, ?, ?, ?)",
                (kind, title, what, why, related, status),
            )
    return TestClient(app)


def test_browse_groups_cheat_sheet_and_glossary(tmp_path):
    page = client(tmp_path).get("/browse").text
    assert page.index(">Commands<") < page.index("git commit -m")
    assert page.index("Glossary") < page.index("Traefik")
    assert "https://example.test#3" in page  # story 2: source link on every entry


def test_e1_exact_command_is_top_three_for_keyword(tmp_path):
    page = client(tmp_path).get("/search", params={"q": "git commit -m"}).text
    keyword = page.split("By exact words")[1]
    assert "git commit -m" in keyword


def test_e5_uncovered_question_shows_no_match(tmp_path):
    response = client(tmp_path).get("/search", params={"q": "How do I deploy to AWS?"})
    assert search.NO_MATCH in response.text
    assert "<ol>" not in response.text  # zero results


def test_search_never_returns_drafts(tmp_path):
    page = client(tmp_path).get("/search", params={"q": "git push force"}).text
    assert "draft only" not in page


def test_empty_and_long_searches_get_a_message(tmp_path):
    c = client(tmp_path)
    assert c.get("/search", params={"q": "  "}).status_code == 400
    long = c.get("/search", params={"q": "x" * 500})
    assert long.status_code == 400 and "too long" in long.text


def test_keyword_ranks_title_matches_first():
    entries = [
        {"title": "Chunking", "what": "about commit", "why": "", "related": ""},
        {"title": "git commit -m", "what": "saves", "why": "", "related": ""},
    ]
    assert search.keyword_search(entries, "commit")[0]["title"] == "git commit -m"


def test_commands_are_matched_on_what_they_do():
    command = {
        "kind": "command",
        "title": 'git commit -m "x #12"',
        "what": "Saves",
        "why": "Links",
        "related": "",
    }
    term = {
        "kind": "term",
        "title": "Fork",
        "what": "A copy",
        "why": "",
        "related": "clone",
    }
    assert search.meaning_text(command) == "Saves Links"
    assert search.meaning_text(term) == "Fork A copy clone"


def test_chat_reply_is_approved_entries_with_source(tmp_path):
    page = client(tmp_path).get("/ask", params={"q": "save my changes with a message"})
    assert page.status_code == 200
    assert "git commit -m" in page.text
    assert "https://example.test#3" in page.text  # story 2
    assert "draft only" not in page.text  # E6: drafts never reach the chat


def test_chat_exact_words_mode_uses_keyword_search(tmp_path):
    page = client(tmp_path).get("/ask", params={"q": "Traefik", "mode": "words"}).text
    assert "Traefik" in page and "by exact words" in page


def test_chat_uncovered_question_says_no_match(tmp_path):
    page = client(tmp_path).get("/ask", params={"q": "How do I deploy to AWS?"}).text
    assert search.NO_MATCH in page
    assert "data-entry" not in page  # E5: zero results


def test_chat_empty_and_long_questions_get_a_message(tmp_path):
    c = client(tmp_path)
    assert c.get("/ask", params={"q": " "}).status_code == 400
    assert c.get("/ask", params={"q": "x" * 500}).status_code == 400


def test_home_is_the_chat_and_works_without_javascript(tmp_path):
    c = client(tmp_path)
    home = c.get("/").text
    assert "Your code cheat sheet." in home
    assert 'method="get" action="/#conversation" data-composer' in home
    page = c.get("/", params={"q": "save my changes with a message"}).text
    assert "git commit -m" in page and "data-turn" in page
