"""AI drafting: Bridget's version (#14). Dhruvi's own version is #6.

For each section with no entries yet, ask the model for cheat-sheet or glossary
entries taken only from that section, and save them as drafts. Nothing drafted
here is public until a reviewer approves it.
"""

import json
import os

PROMPT = """You turn one section of an IS373 course guide into reference entries
for students. Use ONLY what the section says. Do not add commands, flags or facts
that are not in the text. If the section has nothing worth an entry, return none.

Return JSON: {"entries": [ ... ]}. Each entry is either
  {"kind": "command", "title": "<the exact command>", "what": "<what it does>",
   "why": "<why you'd use it, from the text>"}
or
  {"kind": "term", "title": "<the term>", "what": "<plain-English meaning>",
   "related": "<related terms from the text, comma separated>"}
Keep each field under 40 words. At most 4 entries."""

FIELDS = {"title": 200, "what": 1000, "why": 1000, "related": 300}


def groq_complete(section_heading, section_body):
    import httpx

    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("Set GROQ_API_KEY in .env to draft entries.")
    response = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b"),
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": PROMPT},
                {
                    "role": "user",
                    "content": f"Section: {section_heading}\n\n{section_body}",
                },
            ],
        },
        timeout=60,
    )
    if response.status_code >= 400:
        # Groq's message says why (never contains the key), so show it.
        raise DraftError(f"Groq {response.status_code}: {response.text[:300]}")
    return response.json()["choices"][0]["message"]["content"]


class DraftError(Exception):
    pass


def parse_reply(text):
    """Pull the JSON object out of a reply, even if the model wrapped it in prose."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in reply")
    data = json.loads(text[start : end + 1])
    return data.get("entries", []) if isinstance(data, dict) else []


def clean(item):
    """Keep only well-formed entries; return None for anything else."""
    if not isinstance(item, dict) or item.get("kind") not in ("command", "term"):
        return None
    entry = {
        key: str(item.get(key) or "").strip()[:limit] for key, limit in FIELDS.items()
    }
    if not entry["title"] or not entry["what"]:
        return None
    entry["kind"] = item["kind"]
    return entry


def draft_entries(connection, complete=groq_complete, report=print):
    """Draft entries for every section that has none. Return the count saved.

    A section whose reply fails or can't be read is tried once more, then
    skipped with a message, so one bad reply doesn't stop the rest.
    """
    sections = connection.execute("""
        SELECT s.id, s.heading, s.body FROM sections s
        WHERE NOT EXISTS (SELECT 1 FROM entries e WHERE e.section_id = s.id)
        ORDER BY s.id
        """).fetchall()
    saved = 0
    for section in sections:
        items = None
        for attempt in (1, 2):
            try:
                items = parse_reply(complete(section["heading"], section["body"]))
                break
            except (DraftError, ValueError, AttributeError) as error:
                if attempt == 2:
                    report(f"Skipped '{section['heading']}': {error}")
        if items is None:
            continue
        for entry in filter(None, map(clean, items)):
            connection.execute(
                "INSERT INTO entries (section_id, kind, title, what, why, related)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    section["id"],
                    entry["kind"],
                    entry["title"],
                    entry["what"],
                    entry["why"],
                    entry["related"],
                ),
            )
            saved += 1
    return saved
