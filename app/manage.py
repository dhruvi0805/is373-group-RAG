"""Command-line tasks.

python -m app.manage add-reviewer NAME   add or reset a reviewer
python -m app.manage import S01          import (or re-import) a source
python -m app.manage import all          import (or re-import) every source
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


def run_draft():
    from app import drafter

    settings = Settings.load()
    with db.connect(settings.database) as connection:
        count = drafter.draft_entries(connection)
    print(f"Saved {count} draft entries. Review them at /review.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
