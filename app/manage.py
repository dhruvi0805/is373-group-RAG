"""Command-line tasks.

python -m app.manage add-reviewer NAME   add or reset a reviewer
python -m app.manage import S01          import (or re-import) a source
python -m app.manage import all          import (or re-import) every source
python -m app.manage embed               embed new or changed sections (sqlite-vec)
python -m app.manage retrieve "QUESTION" show the sections closest to a question
python -m app.manage draft               AI-draft entries for new sections
"""

import getpass
import sys

from app import auth, db
from app.settings import Settings


def main(argv):
    if argv[:1] == ["import"] and len(argv) == 2:
        return run_import(argv[1])
    if argv == ["draft"]:
        return run_draft()
    if argv == ["embed"]:
        return run_embed()
    if argv[:1] == ["retrieve"] and len(argv) == 2:
        return run_retrieve(argv[1])
    if len(argv) != 2 or argv[0] != "add-reviewer":
        print(__doc__)
        return 2
    if "|" in argv[1] or not argv[1].strip():
        print("Pick a username without a | character.")
        return 1
    password = getpass.getpass("New password (typed, not shown): ")
    if len(password) < 12:
        print("Use at least 12 characters.")
        return 1
    settings = Settings.load()
    db.initialize(settings.database)
    with db.connect(settings.database) as connection:
        connection.execute(
            "INSERT INTO reviewers (username, password_hash) VALUES (?, ?)"
            " ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash",
            (argv[1], auth.hash_password(password)),
        )
    print(f"Reviewer {argv[1]} saved.")
    return 0


def run_import(source_id):
    from app import importer

    wanted = list(importer.SOURCES) if source_id == "all" else [source_id]
    if any(item not in importer.SOURCES for item in wanted):
        print(f"Unknown source. Known: {', '.join(importer.SOURCES)} or all")
        return 1
    settings = Settings.load()
    db.initialize(settings.database)
    for item in wanted:
        with db.connect(settings.database) as connection:
            report = importer.import_source(connection, item)
        if not report["added"] and not report["changed"]:
            print(f"{item}: no changes ({report['unchanged']} sections unchanged).")
        else:
            print(
                f"{item}: {len(report['added'])} added, "
                f"{len(report['changed'])} changed, {report['unchanged']} unchanged."
            )
            for heading in report["changed"]:
                print(f"  changed, sent back to review: {heading}")
    return 0


def run_embed():
    from app import search, vectors

    settings = Settings.load()
    db.initialize(settings.database)
    with db.connect(settings.database) as connection:
        report = vectors.embed_sections(connection, search.default_embedder())
    print(f"Embedded {report['embedded']} sections; {report['unchanged']} unchanged.")
    return 0


def run_retrieve(question):
    from app import search, vectors

    settings = Settings.load()
    with db.connect(settings.database) as connection:
        results = vectors.retrieve(connection, search.default_embedder(), question)
    if not results:
        print("No section is close enough: the sources don't cover this.")
        return 0
    for result in results:
        print(f"{result['score']:.2f}  {result['source_id']}  {result['heading']}")
        print(f"      {result['anchor_url']}")
    return 0


def run_draft():
    from app import drafter

    settings = Settings.load()
    with db.connect(settings.database) as connection:
        count = drafter.draft_entries(connection)
    print(f"Saved {count} draft entries. Review them at /review.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
