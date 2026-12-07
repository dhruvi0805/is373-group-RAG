"""Section embeddings and retrieval (#5). Uses the word-hashing test embedder,
so these check the plumbing, not the real model's quality."""

from app import db, importer, search, vectors

GUIDE = """# Guide

## Create a branch

Start each task on its own branch: `git switch -c my-task`.

## Open a pull request

Push the branch, then open a pull request so a teammate can review it.

## Deploy with Docker

Run `docker compose up -d --build` on the server.
"""


def setup(tmp_path):
    path = tmp_path / "v.sqlite3"
    db.initialize(path)
    connection = db.connect(path)
    importer.import_text(connection, "S01", GUIDE)
    return connection


def test_every_section_is_embedded_once(tmp_path):
    embed = search.HashEmbedder()
    with setup(tmp_path) as c:
        assert vectors.embed_sections(c, embed) == {"embedded": 3, "unchanged": 0}
        assert vectors.embed_sections(c, embed) == {"embedded": 0, "unchanged": 3}
        assert c.execute("SELECT COUNT(*) FROM section_vectors").fetchone()[0] == 3


def test_changed_section_is_embedded_again_without_duplicates(tmp_path):
    embed = search.HashEmbedder()
    with setup(tmp_path) as c:
        vectors.embed_sections(c, embed)
        importer.import_text(c, "S01", GUIDE.replace("its own branch", "a new branch"))
        assert vectors.embed_sections(c, embed) == {"embedded": 1, "unchanged": 2}
        assert c.execute("SELECT COUNT(*) FROM section_vectors").fetchone()[0] == 3


def test_retrieve_finds_the_matching_section_with_its_link(tmp_path):
    embed = search.HashEmbedder()
    with setup(tmp_path) as c:
        vectors.embed_sections(c, embed)
        best = vectors.retrieve(c, embed, "How do I create a git branch?")[0]
        assert best["heading"] == "Create a branch"
        assert best["anchor_url"].endswith("#create-a-branch")
        assert best["source_id"] == "S01" and 0 < best["score"] <= 1
        docker = vectors.retrieve(c, embed, "deploy with docker compose")[0]
        assert docker["heading"] == "Deploy with Docker"


def test_unrelated_question_returns_nothing(tmp_path):
    embed = search.HashEmbedder()
    with setup(tmp_path) as c:
        vectors.embed_sections(c, embed)
        assert vectors.retrieve(c, embed, "grading policy for biology") == []
        assert vectors.retrieve(c, embed, "   ") == []


def test_retrieve_before_anything_is_embedded_is_empty(tmp_path):
    with setup(tmp_path) as c:
        assert vectors.retrieve(c, search.HashEmbedder(), "git branch") == []
