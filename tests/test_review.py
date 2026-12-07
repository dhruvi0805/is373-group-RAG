from fastapi.testclient import TestClient

from app import auth, db
from app.main import create_app
from app.settings import Settings


def setup(tmp_path):
    settings = Settings(database=tmp_path / "t.sqlite3", host="testserver", secret="s")
    client = TestClient(create_app(settings))
    with db.connect(settings.database) as connection:
        connection.execute(
            "INSERT INTO reviewers VALUES ('ann', ?)",
            (auth.hash_password("correct horse battery"),),
        )
        connection.execute(
            "INSERT INTO sources (id, title, url) VALUES ('S01', 'Guide', 'https://example.test')"
        )
        connection.execute(
            "INSERT INTO sections (id, source_id, heading, anchor_url, body, text_hash)"
            " VALUES (1, 'S01', 'Issue to PR', 'https://example.test#3', 'Make focused commits.', 'h')"
        )
        for title in ("git commit -m", "git push --force"):
            connection.execute(
                "INSERT INTO entries (section_id, kind, title, what) VALUES (1, 'command', ?, 'draft text')",
                (title,),
            )
    return client, settings


def sign_in(client):
    return client.post(
        "/login",
        data={"username": "ann", "password": "correct horse battery"},
        follow_redirects=False,
    )


def test_queue_needs_sign_in(tmp_path):
    client, _ = setup(tmp_path)
    response = client.get("/review", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login"
    response = client.post(
        "/review/1", data={"action": "approve"}, follow_redirects=False
    )
    assert response.headers["location"] == "/login"


def test_wrong_password_is_refused(tmp_path):
    client, _ = setup(tmp_path)
    response = client.post("/login", data={"username": "ann", "password": "nope"})
    assert response.status_code == 401
    assert auth.COOKIE not in client.cookies


def test_queue_shows_draft_beside_its_source(tmp_path):
    client, _ = setup(tmp_path)
    sign_in(client)
    page = client.get("/review").text
    assert "git commit -m" in page
    assert "Make focused commits." in page
    assert "https://example.test#3" in page


def test_draft_is_private_until_approved_with_edits(tmp_path):
    client, _ = setup(tmp_path)
    assert "git commit -m" not in client.get("/browse").text  # E6
    sign_in(client)
    client.post(
        "/review/1",
        data={
            "action": "approve",
            "title": "git commit -m",
            "what": "Saves staged changes",
        },
    )
    home = client.get("/browse").text
    assert "Saves staged changes" in home  # story 4: edited text is published
    assert "draft text" not in home


def test_rejected_draft_never_appears(tmp_path):
    client, _ = setup(tmp_path)
    sign_in(client)
    client.post("/review/2", data={"action": "reject"})
    assert "git push --force" not in client.get("/browse").text
    assert "git push --force" not in client.get("/review").text


def test_invalid_input_gets_a_clear_message(tmp_path):
    client, _ = setup(tmp_path)
    sign_in(client)
    missing = client.post("/review/99", data={"action": "approve"})
    assert missing.status_code == 404 and "That entry doesn&#39;t exist" in missing.text
    empty = client.post(
        "/review/1", data={"action": "approve", "title": "", "what": ""}
    )
    assert empty.status_code == 400 and "needs a title" in empty.text
    client.post("/review/2", data={"action": "reject"})
    again = client.post("/review/2", data={"action": "reject"})
    assert again.status_code == 409


def test_forged_cookie_is_ignored():
    good = auth.make_cookie("ann", "s")
    assert auth.read_cookie(good, "s") == "ann"
    assert auth.read_cookie(good.replace("ann", "eve"), "s") is None
    assert auth.read_cookie(good, "other-secret") is None
    assert auth.read_cookie(auth.make_cookie("ann", "s", now=0), "s") is None
