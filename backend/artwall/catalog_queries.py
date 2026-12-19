"""Fixed, parameterized SQL statements for Active result set queries."""

from __future__ import annotations

import sqlite3


def count_page(
    connection: sqlite3.Connection,
    text_terms: str,
    folder_values: str,
    collection_values: str,
) -> int:
    """Count artworks matching the supplied text, folder, and collection filters."""
    total: int = connection.execute(
        """
        WITH text_terms(term) AS (
            SELECT value FROM json_each(?)
        ), folder_values(selected_folder) AS (
            SELECT value FROM json_each(?)
        ), collection_values(source, name) AS (
            SELECT
                json_extract(value, '$.source'),
                json_extract(value, '$.name')
            FROM json_each(?)
        )
        SELECT COUNT(*)
        FROM artworks
        WHERE NOT EXISTS (
            SELECT 1
            FROM text_terms
            WHERE instr(lower(title), lower(text_terms.term)) = 0
              AND instr(lower(coalesce(artist, '')), lower(text_terms.term)) = 0
              AND instr(lower(relative_path), lower(text_terms.term)) = 0
        )
        AND (
            NOT EXISTS (SELECT 1 FROM folder_values)
            OR EXISTS (
                SELECT 1 FROM folder_values
                WHERE substr(relative_path, 1, length(selected_folder) + 1)
                      = selected_folder || '/'
            )
        )
        AND (
            NOT EXISTS (SELECT 1 FROM collection_values)
            OR EXISTS (
                SELECT 1
                FROM collection_values
                JOIN json_each(artworks.collections) AS artwork_collection
                  ON artwork_collection.value = collection_values.name
                WHERE collection_values.source = 'sidecar'
            )
        )
        """,
        (text_terms, folder_values, collection_values),
    ).fetchone()[0]
    return total


def select_page(
    connection: sqlite3.Connection,
    text_terms: str,
    folder_values: str,
    collection_values: str,
    limit: int,
    offset: int,
) -> list[sqlite3.Row]:
    """Select one ordered page matching the supplied Active result filters."""
    return connection.execute(
        """
        WITH text_terms(term) AS (
            SELECT value FROM json_each(?)
        ), folder_values(selected_folder) AS (
            SELECT value FROM json_each(?)
        ), collection_values(source, name) AS (
            SELECT
                json_extract(value, '$.source'),
                json_extract(value, '$.name')
            FROM json_each(?)
        )
        SELECT
            id, sha256, relative_path, title, artist, year, tags, collections,
            width, height, orientation, format, file_size, modified_at
        FROM artworks
        WHERE NOT EXISTS (
            SELECT 1
            FROM text_terms
            WHERE instr(lower(title), lower(text_terms.term)) = 0
              AND instr(lower(coalesce(artist, '')), lower(text_terms.term)) = 0
              AND instr(lower(relative_path), lower(text_terms.term)) = 0
        )
        AND (
            NOT EXISTS (SELECT 1 FROM folder_values)
            OR EXISTS (
                SELECT 1 FROM folder_values
                WHERE substr(relative_path, 1, length(selected_folder) + 1)
                      = selected_folder || '/'
            )
        )
        AND (
            NOT EXISTS (SELECT 1 FROM collection_values)
            OR EXISTS (
                SELECT 1
                FROM collection_values
                JOIN json_each(artworks.collections) AS artwork_collection
                  ON artwork_collection.value = collection_values.name
                WHERE collection_values.source = 'sidecar'
            )
        )
        ORDER BY relative_path COLLATE NOCASE, relative_path, id
        LIMIT ? OFFSET ?
        """,
        (text_terms, folder_values, collection_values, limit, offset),
    ).fetchall()
