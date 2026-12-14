"""The base class for every table in this folder. A subclass names its table and columns; this file supplies
the shared 'create the table if missing, then insert each row' push.
"""
from abc import ABC
from typing import List, Dict, Any, Optional

from socials.utils.logger_util import _log as log
from socials.db.postgres_util import get_postgres_connection, create_table_if_not_exists, insert_data

class BaseStorage(ABC):
    """One subclass per database table. Subclasses implement _get_table_name and _get_table_schema (and
    _get_conflict_column when a duplicate row should be skipped). push_content is shared.
    """
    def __init__(self, profile_name: str):
        self.profile_name = profile_name
        self.table_name = self._get_table_name()

    def _get_conflict_column(self) -> Optional[str]:
        """Column used for ON CONFLICT when inserting (a duplicate is skipped). Subclasses override it; None means
        a plain insert."""
        return None

    def push_content(self, content: List[Dict[str, Any]], batch_id: str, verbose: bool = False) -> bool:
        """Create the table if needed, then insert every row. Returns True only when ALL rows were stored, and
        callers rely on that: a post is marked done only after its push returned True.
        """
        try:
            conn = get_postgres_connection(verbose)
            if not conn:
                return False

            table_name = self.table_name

            if not create_table_if_not_exists(conn, table_name, self._get_table_schema(), verbose):
                log(f"Failed to create table {table_name}", verbose, is_error=True, log_caller_file="base_storage.py")
                conn.close()
                return False

            success_count = 0
            for item in content:
                conflict_column = self._get_conflict_column()

                record = {**item}

                if insert_data(conn, table_name, record, verbose, conflict_column=conflict_column):
                    success_count += 1
                else:
                    log(f"Failed to insert item into {table_name}", verbose, is_error=True, log_caller_file="base_storage.py")

            conn.close()

            if success_count == len(content):
                log(f"Pushed {len(content)} items to {table_name}", verbose, log_caller_file="base_storage.py")
                return True
            else:
                log(f"Only pushed {success_count}/{len(content)} items to {table_name}", verbose, is_error=True, log_caller_file="base_storage.py")
                return False

        except Exception as e:
            log(f"Failed to push content to {self.table_name}: {e}", verbose, is_error=True, log_caller_file="base_storage.py")
            return False


    def update_status(self, content_id: str, status: str, additional_updates: Optional[Dict[str, Any]] = None, verbose: bool = False) -> bool:
        """Not implemented here; storage classes that need it override it."""
        raise NotImplementedError("update_status must be implemented by platform-specific storage classes")


    def get_all_processed_urls(self, verbose: bool = False) -> List[str]:
        """Not implemented here; storage classes that track processed posts override it."""
        raise NotImplementedError("get_all_processed_urls must be implemented by platform-specific storage classes")
