"""Source import (#5, owner Ann).

Fetch a source, split it into sections by heading, and store each section in the
`sections` table with a sha256 hash of its text. On a re-import, skip sections
whose hash is unchanged and report the ones that changed.
"""


def import_source(connection, source_id: str, url: str) -> dict:
    """Return {"added": [...], "changed": [...], "unchanged": n}."""
    raise NotImplementedError("Ann builds this in #5")
