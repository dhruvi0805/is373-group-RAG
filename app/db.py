"""The tables every slice shares. Change them in a PR the whole team reviews."""

import sqlite3
from pathlib import Path

SCHEMA = """
-- One row per permitted source (S01 to S05 in docs/plan.md).
CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,          -- 'S01'
    title TEXT NOT NULL,
    url TEXT NOT NULL,            -- final URL after redirects
    imported_at TEXT
);

-- One row per section of a source. Ann's importer fills this (#5).
CREATE TABLE IF NOT EXISTS sections (
    id INTEGER PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES sources(id),
    heading TEXT NOT NULL,
    anchor_url TEXT NOT NULL,     -- link straight to this section
    body TEXT NOT NULL,
    text_hash TEXT NOT NULL,      -- sha256 of body; unchanged hash = skip on re-import
    UNIQUE (source_id, anchor_url) -- a source can have several files (#5)
);

-- One row per cheat-sheet or glossary entry. Dhruvi's drafter adds drafts (#6);
-- the review queue moves them to approved or rejected (#7).
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    section_id INTEGER NOT NULL REFERENCES sections(id),
    kind TEXT NOT NULL CHECK (kind IN ('command', 'term')),
    title TEXT NOT NULL,          -- the command or the term
    what TEXT NOT NULL,           -- what it does / plain-English meaning
    why TEXT NOT NULL DEFAULT '', -- why you'd use it (commands)
    related TEXT NOT NULL DEFAULT '', -- related terms, comma separated (terms)
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'approved', 'rejected')),
    reviewed_by TEXT,
    reviewed_at TEXT
);

-- People allowed to approve, edit or reject drafts (#7). Added with
-- `python -m app.manage add-reviewer NAME`; there is no public signup.
CREATE TABLE IF NOT EXISTS reviewers (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def load_vectors(connection: sqlite3.Connection) -> None:
    """Load sqlite-vec, which stores and searches section embeddings (#5).
    Only the embed and retrieve steps call this, so the site's pages still work
    on a Python whose SQLite can't load extensions."""
    import sqlite_vec

    connection.enable_load_extension(True)
    sqlite_vec.load(connection)
    connection.enable_load_extension(False)


def initialize(path: Path) -> None:
    with connect(path) as connection:
        connection.executescript(SCHEMA)
    _allow_repeated_headings(path)


def _allow_repeated_headings(path: Path) -> None:
    """Older databases made a heading unique per source. Two files of one source
    can share a heading ("Summary"), so sections are now unique by their link.
    Rebuild the table once, keeping every id so entries still point to it."""
    with connect(path) as connection:
        sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'sections'"
        ).fetchone()[0]
    if "UNIQUE (source_id, heading)" not in sql:
        return
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.executescript("""
            BEGIN;
            CREATE TABLE sections_new (
                id INTEGER PRIMARY KEY,
                source_id TEXT NOT NULL REFERENCES sources(id),
                heading TEXT NOT NULL,
                anchor_url TEXT NOT NULL,
                body TEXT NOT NULL,
                text_hash TEXT NOT NULL,
                UNIQUE (source_id, anchor_url)
            );
            INSERT INTO sections_new SELECT id, source_id, heading, anchor_url, body,
                text_hash FROM sections;
            DROP TABLE sections;
            ALTER TABLE sections_new RENAME TO sections;
            COMMIT;
            """)
    finally:
        connection.close()


def approved_entries(connection: sqlite3.Connection):
    """Only approved entries are ever public (stories 3 and 4, E6)."""
    return connection.execute("""
        SELECT e.*, s.heading, s.anchor_url, s.source_id, s.body AS section_body,
               src.title AS source_title
        FROM entries e JOIN sections s ON s.id = e.section_id
        JOIN sources src ON src.id = s.source_id
        WHERE e.status = 'approved'
        ORDER BY e.kind, e.title
        """).fetchall()


def all_sections(connection: sqlite3.Connection):
    """Every imported passage with its source, for grounded answers (#22)."""
    return connection.execute("""
        SELECT s.id, s.source_id, s.heading, s.anchor_url, s.body,
               src.title AS source_title
        FROM sections s JOIN sources src ON src.id = s.source_id
        ORDER BY s.id
        """).fetchall()
