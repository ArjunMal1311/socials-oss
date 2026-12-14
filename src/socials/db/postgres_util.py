"""Low-level database helpers every storage class builds on: open a connection, create a table, select,
insert, upsert and update with safely quoted identifiers.

The database is a local SQLite file (data/socials.db, or SOCIALS_DB_PATH) unless POSTGRES_DB is set to a
postgresql:// URL. The SQL here and in the storage classes is Postgres SQL; sqlite_compat translates it.
"""
import os
import psycopg2

from psycopg2 import sql
from dotenv import load_dotenv
from psycopg2.extras import Json

from typing import List, Dict, Any, Optional, Union
from socials.db import sqlite_compat
from socials.utils.logger_util import _log as log

load_dotenv()

CONNECT_OPTIONS = {
    "connect_timeout": 15,
    "keepalives": 1,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
    "tcp_user_timeout": 60000,
}

def using_postgres() -> bool:
    return bool((os.getenv("POSTGRES_DB") or "").strip())


def database_label() -> str:
    """Where the data lives, for messages: the SQLite file path, or 'Postgres (POSTGRES_DB)'."""
    return "Postgres (POSTGRES_DB)" if using_postgres() else sqlite_compat.default_path()


def get_postgres_connection(verbose: bool = False) -> Any:
    """Connect to the database: Postgres when POSTGRES_DB is set, else the local SQLite file. Returns None, after
    logging why, if it cannot be opened.
    """
    db_url = (os.getenv("POSTGRES_DB") or "").strip()
    if not db_url:
        try:
            return sqlite_compat.connect()
        except Exception as e:
            log(f"[ERROR] Failed to open the local database {sqlite_compat.default_path()}: {e}", verbose,
                is_error=True, log_caller_file="postgres_util.py")
            return None
    try:

        if verbose:
            log("[HITTING DATABASE] Connecting to PostgreSQL database.", verbose, log_caller_file="postgres_util.py")
        conn = psycopg2.connect(db_url, **CONNECT_OPTIONS)
        if verbose:
            log("Successfully connected to PostgreSQL database.", verbose, log_caller_file="postgres_util.py")
        return conn
    except Exception as e:
        log(f"[ERROR] Failed to connect to PostgreSQL database: {e}", verbose, is_error=True, log_caller_file="postgres_util.py")
        return None

get_connection = get_postgres_connection


def create_table_if_not_exists(conn: Any, table_name: str, schema: Dict[str, str], verbose: bool = False) -> bool:
    """CREATE TABLE IF NOT EXISTS from a {column: type} dict. Returns True on success."""
    try:
        cursor = conn.cursor()
        
        columns = [sql.SQL("{} {}").format(sql.Identifier(col), sql.SQL(col_type))
                  for col, col_type in schema.items()]

        create_query = sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(
            sql.Identifier(table_name),
            sql.SQL(', ').join(columns)
        )

        cursor.execute(create_query)
        
        existing_columns = set(sqlite_compat.table_columns(cursor, table_name))
        
        for col, col_type in schema.items():
            if col not in existing_columns:
                log(f"Adding missing column '{col}' to table '{table_name}'.", verbose, log_caller_file="postgres_util.py")
                alter_query = sql.SQL("ALTER TABLE {} ADD COLUMN {} {}").format(
                    sql.Identifier(table_name),
                    sql.Identifier(col),
                    sql.SQL(col_type)
                )
                try:
                    cursor.execute(alter_query)
                except Exception:
                    if not sqlite_compat.is_sqlite(conn):
                        raise
                    # SQLite cannot add a column whose default is not a constant: add it without the default
                    bare = col_type.split(" DEFAULT ")[0].replace("NOT NULL", "")
                    cursor.execute(sql.SQL("ALTER TABLE {} ADD COLUMN {} {}").format(
                        sql.Identifier(table_name), sql.Identifier(col), sql.SQL(bare)))

        conn.commit()
        if verbose:
            log(f"Table '{table_name}' created/verified successfully.", verbose, log_caller_file="postgres_util.py")
        return True
    except Exception as e:
        log(f"[ERROR] Failed to create/verify table '{table_name}': {e}", verbose, is_error=True, log_caller_file="postgres_util.py")
        if conn:
            conn.rollback()
        return False

def select_data(conn: Any, table_name: str, where_clause: str = "", params: tuple = (), verbose: bool = False, columns: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """SELECT rows as dicts. Pass `columns` to read only what you need: some tables hold large payloads and
    SELECT * has timed out.
    """
    try:
        cursor = conn.cursor()

        projection = (
            sql.SQL(", ").join(sql.Identifier(c) for c in columns)
            if columns else sql.SQL("*")
        )

        if where_clause:
            query = sql.SQL("SELECT {} FROM {} WHERE {}").format(
                projection,
                sql.Identifier(table_name),
                sql.SQL(where_clause)
            )
        else:
            query = sql.SQL("SELECT {} FROM {}").format(projection, sql.Identifier(table_name))

        cursor.execute(query, params)
        col_names = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()

        results = [dict(zip(col_names, row)) for row in rows]
        log(f"Selected {len(results)} rows from '{table_name}'.", verbose, log_caller_file="postgres_util.py")
        return results
    except Exception as e:
        log(f"[ERROR] Failed to select from '{table_name}': {e}", verbose, is_error=True, log_caller_file="postgres_util.py")
        return []

def insert_data(
    conn: Any,
    table_name: str,
    data: Dict[str, Any],
    verbose: bool = False,
    conflict_column: Union[str, List[str], None] = None,
) -> bool:
    """Insert one row. With a conflict_column (or list of columns), a duplicate is skipped silently; with None it is
    a plain insert and a duplicate is an error. Returns True on success."""
    try:
        cursor = conn.cursor()
        columns = list(data.keys())

        values = []
        for value in data.values():
            if isinstance(value, dict):
                values.append(Json(value))
            else:
                values.append(value)

        conflict_columns = conflict_column if isinstance(conflict_column, list) else ([conflict_column] if conflict_column else None)
        if conflict_columns:
            insert_query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT ({}) DO NOTHING").format(
                sql.Identifier(table_name),
                sql.SQL(', ').join(map(sql.Identifier, columns)),
                sql.SQL(', ').join(sql.Placeholder() for _ in columns),
                sql.SQL(', ').join(map(sql.Identifier, conflict_columns)),
            )
        else:
            insert_query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                sql.Identifier(table_name),
                sql.SQL(', ').join(map(sql.Identifier, columns)),
                sql.SQL(', ').join(sql.Placeholder() for _ in columns)
            )

        cursor.execute(insert_query, values)
        conn.commit()

        if cursor.rowcount > 0:
            log(f"Inserted record into '{table_name}'.", verbose, log_caller_file="postgres_util.py")
        else:
            log(f"Skipped duplicate record for '{table_name}' (id already exists).", verbose, log_caller_file="postgres_util.py")

        return True
    except Exception as e:
        log(f"[ERROR] Failed to insert into '{table_name}': {e}", verbose, is_error=True, log_caller_file="postgres_util.py")
        if conn:
            conn.rollback()
        return False

def upsert_data(conn: Any, table_name: str, data: Dict[str, Any], verbose: bool = False, *, conflict_column: str) -> bool:
    """Insert one row, or update it when conflict_column already exists. Returns True on success."""
    try:
        cursor = conn.cursor()
        columns = list(data.keys())

        values = []
        for value in data.values():
            if isinstance(value, dict):
                values.append(Json(value))
            else:
                values.append(value)

        set_clause = sql.SQL(', ').join(
            sql.SQL("{} = EXCLUDED.{}").format(sql.Identifier(col), sql.Identifier(col))
            for col in columns
        )

        upsert_query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT ({}) DO UPDATE SET {}").format(
            sql.Identifier(table_name),
            sql.SQL(', ').join(map(sql.Identifier, columns)),
            sql.SQL(', ').join(sql.Placeholder() for _ in columns),
            sql.Identifier(conflict_column),
            set_clause
        )

        cursor.execute(upsert_query, values)
        conn.commit()

        if cursor.rowcount > 0:
            log(f"Upserted record into '{table_name}'.", verbose, log_caller_file="postgres_util.py")
        else:
            log(f"No changes made to '{table_name}' during upsert.", verbose, log_caller_file="postgres_util.py")

        return True
    except Exception as e:
        log(f"[ERROR] Failed to upsert into '{table_name}': {e}", verbose, is_error=True, log_caller_file="postgres_util.py")
        if conn:
            conn.rollback()
        return False

def update_data(conn: Any, table_name: str, updates: Dict[str, Any], where_clause: str, params: tuple = (), verbose: bool = False) -> bool:
    """UPDATE columns of the rows matching a where clause. Returns True on success."""
    try:
        cursor = conn.cursor()
        set_clause = sql.SQL(', ').join(
            sql.SQL("{} = {}").format(sql.Identifier(col), sql.Placeholder())
            for col in updates.keys()
        )

        values = []
        for value in updates.values():
            if isinstance(value, dict):
                values.append(Json(value))
            else:
                values.append(value)

        update_query = sql.SQL("UPDATE {} SET {} WHERE {}").format(
            sql.Identifier(table_name),
            set_clause,
            sql.SQL(where_clause)
        )

        cursor.execute(update_query, values + list(params))
        conn.commit()
        log(f"Updated records in '{table_name}'.", verbose, log_caller_file="postgres_util.py")
        return True
    except Exception as e:
        log(f"[ERROR] Failed to update '{table_name}': {e}", verbose, is_error=True, log_caller_file="postgres_util.py")
        if conn:
            conn.rollback()
        return False
