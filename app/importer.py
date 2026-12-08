"""Source import: Bridget's first version (#14, S01); Ann added S02-S05 (#5).

Fetch each source's Markdown files, split them into sections by heading, and store
each section with a sha256 hash of its text. A section is identified by its link
(file page + heading anchor), so two files can share a heading without clashing.
Re-importing skips unchanged sections, updates changed ones and sends their
entries back to review (story 5, E7).
"""

import hashlib
import re
from datetime import datetime, timezone

SOURCES = {
    "S01": {
        "title": "Linux, Vim, Git, Docker and Python Survival Guide",
        "url": "https://github.com/kaw393939/linux_vim_git_docker_python_survival_guide",
        "files": [
            {
                "page": "https://github.com/kaw393939/linux_vim_git_docker_python_survival_guide",
                "raw": "https://raw.githubusercontent.com/kaw393939/"
                "linux_vim_git_docker_python_survival_guide/main/README.md",
            },
        ],
    },
    "S02": {
        "title": "Server Studio (373_hosting) book",
        "url": "https://github.com/kaw393939/373_hosting",
        "files": [
            {
                "page": "https://github.com/kaw393939/373_hosting/blob/main/book/04-deploy.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/373_hosting/main/book/04-deploy.md",
            },
            {
                "page": "https://github.com/kaw393939/373_hosting/blob/main/book/07-operations.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/373_hosting/main/book/07-operations.md",
            },
            {
                "page": "https://github.com/kaw393939/373_hosting/blob/main/book/10-application-delivery.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/373_hosting/main/book/10-application-delivery.md",
            },
        ],
    },
    "S03": {
        "title": "App Studio (is373-app-studio) README",
        "url": "https://github.com/kaw393939/is373-app-studio",
        "files": [
            {
                "page": "https://github.com/kaw393939/is373-app-studio/blob/main/README.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/is373-app-studio/main/README.md",
            },
        ],
    },
    "S04": {
        "title": "IS373 Studio course site: overview and milestones",
        "url": "https://kaw393939.github.io/is373-studio/course/overview.html",
        "files": [
            {
                "page": "https://github.com/kaw393939/is373-studio/blob/main/docs/course/overview.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/is373-studio/main/docs/course/overview.md",
            },
            {
                "page": "https://github.com/kaw393939/is373-studio/blob/main/docs/course/milestones.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/is373-studio/main/docs/course/milestones.md",
            },
        ],
    },
    "S05": {
        "title": "IS373 RAG student guides",
        "url": "https://kaw393939.github.io/is373-rag/students/",
        "files": [
            {
                "page": "https://github.com/kaw393939/is373-rag/blob/main/docs/students/embeddings.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/is373-rag/main/docs/students/embeddings.md",
            },
            {
                "page": "https://github.com/kaw393939/is373-rag/blob/main/docs/students/chunking.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/is373-rag/main/docs/students/chunking.md",
            },
            {
                "page": "https://github.com/kaw393939/is373-rag/blob/main/docs/students/data-choices.md",
                "raw": "https://raw.githubusercontent.com/kaw393939/is373-rag/main/docs/students/data-choices.md",
            },
        ],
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


def anchors(headings):
    """GitHub-style anchors; a repeated heading gets -1, -2… like GitHub does."""
    seen = {}
    for heading in headings:
        base = slug(heading)
        count = seen.get(base, 0)
        seen[base] = count + 1
        yield base if count == 0 else f"{base}-{count}"


def import_text(connection, source_id, markdown, page=None):
    """Store one file's sections. Return {"added", "changed", "unchanged"}."""
    source = SOURCES[source_id]
    page = page or source["files"][0]["page"]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection.execute(
        "INSERT INTO sources (id, title, url, imported_at) VALUES (?, ?, ?, ?)"
        " ON CONFLICT(id) DO UPDATE SET imported_at = excluded.imported_at",
        (source_id, source["title"], source["url"], now),
    )
    report = {"added": [], "changed": [], "unchanged": 0}
    sections = split_sections(markdown)
    for (heading, body), anchor in zip(sections, anchors(h for h, _ in sections)):
        digest = hashlib.sha256(body.encode()).hexdigest()
        link = f"{page}#{anchor}"
        row = connection.execute(
            "SELECT id, text_hash FROM sections WHERE source_id = ? AND anchor_url = ?",
            (source_id, link),
        ).fetchone()
        if row is None:
            connection.execute(
                "INSERT INTO sections (source_id, heading, anchor_url, body, text_hash)"
                " VALUES (?, ?, ?, ?, ?)",
                (source_id, heading, link, body, digest),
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
    """Fetch every file of a known source over HTTPS and import them."""
    if fetch is None:
        import httpx

        def fetch(url):
            response = httpx.get(url, timeout=20, follow_redirects=True)
            response.raise_for_status()
            return response.text

    report = {"added": [], "changed": [], "unchanged": 0}
    for file in SOURCES[source_id]["files"]:
        part = import_text(connection, source_id, fetch(file["raw"]), file["page"])
        report["added"] += part["added"]
        report["changed"] += part["changed"]
        report["unchanged"] += part["unchanged"]
    return report
