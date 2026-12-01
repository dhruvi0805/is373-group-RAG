"""Command-line tasks. Usage: python -m app.manage add-reviewer NAME"""

import getpass
import sys

from app import auth, db
from app.settings import Settings


def main(argv):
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


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
