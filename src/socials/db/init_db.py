"""`./socials db init`: create every table the pipeline uses (safe to run again; it only adds what is missing).

Each storage class already knows its own columns; this runs them all once, plus the two tables no class owns
(accounts + creator_targets come from the targets storage, learning_reviews is defined here).
"""
import sys
from typing import List

from socials.db.creator_analyses import InstagramCreatorAnalysesStorage
from socials.db.ideas import InstagramIdeasStorage
from socials.db.learning import InstagramLearningStorage
from socials.db.niche_brain import InstagramNicheBrainStorage
from socials.db.postgres_util import create_table_if_not_exists, database_label, get_postgres_connection
from socials.db.posts import InstagramPostsStorage
from socials.db.scouter import InstagramScouterStorage
from socials.db.scripts import InstagramScriptsStorage
from socials.db.targets import ACCOUNT_SCHEMA, ACCOUNTS_TABLE, InstagramTargetsStorage

LEARNING_REVIEWS_SQL = """
CREATE TABLE IF NOT EXISTS learning_reviews (
    profile_slug TEXT NOT NULL,
    learning_id  UUID NOT NULL,
    reviewed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (profile_slug, learning_id)
)"""

STORAGES = [InstagramScouterStorage, InstagramPostsStorage, InstagramLearningStorage, InstagramIdeasStorage,
            InstagramScriptsStorage, InstagramNicheBrainStorage, InstagramCreatorAnalysesStorage]


def init_db(verbose: bool = False) -> List[str]:
    """Create or update every table. Returns the table names. Raises RuntimeError on failure."""
    conn = get_postgres_connection(verbose)
    if not conn:
        raise ConnectionError(f"could not open the database {database_label()}; if POSTGRES_DB is set, check it is a full postgresql:// URL")
    created: List[str] = []
    try:
        # order matters: creators refers to accounts, creator_targets refers to creators
        if not create_table_if_not_exists(conn, ACCOUNTS_TABLE, ACCOUNT_SCHEMA, verbose):
            raise RuntimeError("could not create table accounts")
        for cls in STORAGES:
            storage = cls("init")
            if not create_table_if_not_exists(conn, storage.table_name, storage._get_table_schema(), verbose):
                raise RuntimeError(f"could not create table {storage.table_name}")
            created.append(storage.table_name)
        InstagramTargetsStorage("init")._ensure(conn, verbose)
        created += ["accounts", "creator_targets"]
        with conn.cursor() as cur:
            cur.execute(LEARNING_REVIEWS_SQL)
        conn.commit()
        created.append("learning_reviews")
    finally:
        conn.close()
    return sorted(set(created))


def main() -> None:
    try:
        tables = init_db(verbose="-v" in sys.argv)
    except (RuntimeError, ConnectionError) as e:
        print(f"db init failed: {e}")
        sys.exit(1)
    print(f"db init ok: {len(tables)} tables ({', '.join(tables)})")


if __name__ == "__main__":
    main()
