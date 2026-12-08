"""Embeddings for every imported section, stored in SQLite with sqlite-vec (#5).

Ann's half of the hand-off: ``embed_sections`` turns each section into a vector
and stores it; ``retrieve`` finds the sections closest in meaning to a question.
Bridget's chat calls ``retrieve`` and sends those sections to Groq.

The model is the one the app already uses for search (all-MiniLM-L6-v2, run on
the server, no API call), so questions and sections are compared the same way.
A section is only embedded again when its text changes, so re-running is cheap
and never makes duplicates.
"""

import sqlite_vec

from app import db

FLOOR = 0.30  # cosine similarity below this counts as no match (same as search)
TOP = 4  # sections handed to the model per question
MAX_TEXT = 2000  # characters per section sent to the model (it reads ~256 tokens)


def section_text(heading, body):
    """What gets embedded: the heading carries the topic, the body the details."""
    return f"{heading}\n{body}"[:MAX_TEXT]


def _ensure_tables(connection, dimensions):
    """One vector table for one model size; a different model rebuilds it."""
    connection.execute("""
        CREATE TABLE IF NOT EXISTS section_embeddings (
            section_id INTEGER PRIMARY KEY REFERENCES sections(id),
            text_hash TEXT NOT NULL,     -- the section text this vector was made from
            dimensions INTEGER NOT NULL
        )""")
    row = connection.execute(
        "SELECT dimensions FROM section_embeddings LIMIT 1"
    ).fetchone()
    if row and row[0] != dimensions:
        connection.execute("DROP TABLE IF EXISTS section_vectors")
        connection.execute("DELETE FROM section_embeddings")
    connection.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS section_vectors USING vec0("
        f"section_id INTEGER PRIMARY KEY, embedding float[{int(dimensions)}]"
        " distance_metric=cosine)"
    )


def embed_sections(connection, embedder, batch=32):
    """Embed new or changed sections. Return {"embedded", "unchanged"}."""
    rows = connection.execute("""
        SELECT s.id, s.heading, s.body, s.text_hash FROM sections s ORDER BY s.id
        """).fetchall()
    if not rows:
        return {"embedded": 0, "unchanged": 0}
    db.load_vectors(connection)
    probe = [float(v) for v in embedder([section_text(rows[0][1], rows[0][2])])[0]]
    _ensure_tables(connection, len(probe))
    done = dict(
        connection.execute("SELECT section_id, text_hash FROM section_embeddings")
    )
    todo = [row for row in rows if done.get(row[0]) != row[3]]
    for start in range(0, len(todo), batch):
        chunk = todo[start : start + batch]
        vectors = embedder([section_text(row[1], row[2]) for row in chunk])
        for row, vector in zip(chunk, vectors):
            connection.execute(
                "DELETE FROM section_vectors WHERE section_id = ?", (row[0],)
            )
            connection.execute(
                "INSERT INTO section_vectors (section_id, embedding) VALUES (?, ?)",
                (row[0], sqlite_vec.serialize_float32([float(v) for v in vector])),
            )
            connection.execute(
                "INSERT INTO section_embeddings (section_id, text_hash, dimensions)"
                " VALUES (?, ?, ?) ON CONFLICT(section_id) DO UPDATE SET"
                " text_hash = excluded.text_hash, dimensions = excluded.dimensions",
                (row[0], row[3], len(probe)),
            )
    return {"embedded": len(todo), "unchanged": len(rows) - len(todo)}


def retrieve(connection, embedder, question, top=TOP, floor=FLOOR):
    """The sections closest in meaning to the question, best first.

    Each result has its source, heading, link and text, plus a score from 0 to 1
    (cosine similarity). Nothing above the floor means the sources don't cover it.
    """
    exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'section_vectors'"
    ).fetchone()
    if not question.strip() or not exists:
        return []
    db.load_vectors(connection)
    query = sqlite_vec.serialize_float32([float(v) for v in embedder([question])[0]])
    hits = connection.execute(
        "SELECT section_id, distance FROM section_vectors"
        " WHERE embedding MATCH ? AND k = ? ORDER BY distance",
        (query, top),
    ).fetchall()
    results = []
    for section_id, distance in hits:
        score = 1 - distance
        if score < floor:
            continue
        row = connection.execute(
            """SELECT s.id, s.source_id, src.title AS source_title, s.heading,
                      s.anchor_url, s.body
               FROM sections s JOIN sources src ON src.id = s.source_id
               WHERE s.id = ?""",
            (section_id,),
        ).fetchone()
        results.append({**dict(row), "score": round(score, 3)})
    return results
