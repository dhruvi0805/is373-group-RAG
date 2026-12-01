"""AI drafting (#6, owner Dhruvi).

For each section, ask the model for cheat-sheet or glossary entries and save them
in `entries` with status 'draft' and the section_id they came from.
"""


def draft_entries(connection, section_ids: list[int]) -> int:
    """Return how many draft entries were saved."""
    raise NotImplementedError("Dhruvi builds this in #6")
