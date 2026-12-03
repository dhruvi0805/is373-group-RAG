"""Source import: Bridget's version (#14). Ann's own version is #5.

Fetch a source, split it into sections by heading, and store each section with a
sha256 hash of its text. Re-importing skips unchanged sections, updates changed
ones and sends their entries back to review (story 5, E7).
"""

import hashlib
import re
from datetime import datetime, timezone

SOURCES = {
    "S01": {
        "title": "Linux, Vim, Git, Docker and Python Survival Guide",
        "page": "https://github.com/kaw393939/linux_vim_git_docker_python_survival_guide",
        "raw": "https://raw.githubusercontent.com/kaw393939/"
        "linux_vim_git_docker_python_survival_guide/main/README.md",
    },
}


def slug(heading):
    """GitHub's heading anchor: lowercase, drop punctuation, spaces to hyphens."""
    text = re.sub(r"[^\w\- ]", "", heading.lower())
    return text.replace(" ", "-")


def split_sections(markdown):
    """Return [(heading, body)] for every ## or ### heading with text under it."""
    sections, heading, lines = [], None, []
    for line in markdown.splitlines():
        match = re.match(r"^#{2,3}\s+(.*)", line)
        if match:
            if heading and "\n".join(lines).strip():
                sections.append((heading, "\n".join(lines).strip()))
            heading, lines = match.group(1).strip(), []
        elif heading:
            if re.match(r"^\[\d+\]:", line):  # link reference lines at the end
                continue
            lines.append(line)
    if heading and "\n".join(lines).strip():
        sections.append((heading, "\n".join(lines).strip()))
    return sections


def import_text(connection, source_id, markdown):
    """Store a source's sections. Return {"added", "changed", "unchanged"}."""
    source = SOURCES[source_id]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection.execute(
        "INSERT INTO sources (id, title, url, imported_at) VALUES (?, ?, ?, ?)"
        " ON CONFLICT(id) DO UPDATE SET imported_at = excluded.imported_at",
        (source_id, source["title"], source["page"], now),
    )
    report = {"added": [], "changed": [], "unchanged": 0}
    for heading, body in split_sections(markdown):
        digest = hashlib.sha256(body.encode()).hexdigest()
        row = connection.execute(
            "SELECT id, text_hash FROM sections WHERE source_id = ? AND heading = ?",
            (source_id, heading),
        ).fetchone()
        if row is None:
            connection.execute(
                "INSERT INTO sections (source_id, heading, anchor_url, body, text_hash)"
                " VALUES (?, ?, ?, ?, ?)",
                (source_id, heading, f"{source['page']}#{slug(heading)}", body, digest),
            )
            report["added"].append(heading)
        elif row["text_hash"] == digest:
            report["unchanged"] += 1
        else:
            connection.execute(
                "UPDATE sections SET body = ?, text_hash = ? WHERE id = ?",
                (body, digest, row["id"]),
            )
            # The source changed, so a person checks these entries again.
            connection.execute(
                "UPDATE entries SET status = 'draft', reviewed_by = NULL,"
                " reviewed_at = NULL WHERE section_id = ? AND status = 'approved'",
                (row["id"],),
            )
            report["changed"].append(heading)
    return report


def import_source(connection, source_id, fetch=None):
    """Fetch a known source over HTTPS and import it."""
    if fetch is None:
        import httpx

        def fetch(url):
            response = httpx.get(url, timeout=20, follow_redirects=True)
            response.raise_for_status()
            return response.text

    return import_text(connection, source_id, fetch(SOURCES[source_id]["raw"]))
