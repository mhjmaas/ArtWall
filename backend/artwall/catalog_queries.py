"""Fixed, parameterized SQL statements for Active result set queries."""

from __future__ import annotations

import sqlite3

from artwall.catalog_page import MAX_CATALOG_ORDER, CatalogCursor


def count_page(
    connection: sqlite3.Connection,
    text_terms: str,
    folder_values: str,
    collection_values: str,
    saved_search_values: str,
    favorite: bool | None = None,
) -> int:
    """Count artworks matching the supplied Active result filters."""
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
        ), saved_search_values(name, text_terms, folder_values, collection_values) AS (
            SELECT
                json_extract(value, '$.name'),
                json_extract(value, '$.text_terms'),
                json_extract(value, '$.folder_values'),
                json_extract(value, '$.collection_values')
            FROM json_each(?)
        ), saved_search_text_terms(search_name, term) AS (
            SELECT saved_search_values.name, json_each.value
            FROM saved_search_values, json_each(saved_search_values.text_terms)
        ), saved_search_folder_values(search_name, selected_folder) AS (
            SELECT saved_search_values.name, json_each.value
            FROM saved_search_values, json_each(saved_search_values.folder_values)
        ), saved_search_collection_values(search_name, source, name) AS (
            SELECT
                saved_search_values.name,
                json_extract(json_each.value, '$.source'),
                json_extract(json_each.value, '$.name')
            FROM saved_search_values, json_each(saved_search_values.collection_values)
        )
        SELECT COUNT(*)
        FROM artworks
        WHERE (? IS NULL OR artworks.favorite = ?)
          AND NOT EXISTS (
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
                WHERE (
                    collection_values.source = 'sidecar'
                    AND EXISTS (
                        SELECT 1
                        FROM json_each(artworks.collections) AS artwork_collection
                        WHERE artwork_collection.value = collection_values.name
                    )
                ) OR (
                    collection_values.source = 'saved-search'
                    AND EXISTS (
                        SELECT 1
                        FROM saved_search_values
                        WHERE saved_search_values.name = collection_values.name
                          AND NOT EXISTS (
                              SELECT 1
                              FROM saved_search_text_terms
                              WHERE saved_search_text_terms.search_name =
                                    saved_search_values.name
                                AND instr(lower(artworks.title), lower(saved_search_text_terms.term)) = 0
                                AND instr(lower(coalesce(artworks.artist, '')), lower(saved_search_text_terms.term)) = 0
                                AND instr(lower(artworks.relative_path), lower(saved_search_text_terms.term)) = 0
                          )
                          AND (
                              NOT EXISTS (
                                  SELECT 1 FROM saved_search_folder_values
                                  WHERE saved_search_folder_values.search_name =
                                        saved_search_values.name
                              )
                              OR EXISTS (
                                  SELECT 1 FROM saved_search_folder_values
                                  WHERE saved_search_folder_values.search_name =
                                        saved_search_values.name
                                AND substr(artworks.relative_path, 1, length(saved_search_folder_values.selected_folder) + 1)
                                    = saved_search_folder_values.selected_folder || '/'
                              )
                          )
                          AND (
                              NOT EXISTS (
                                  SELECT 1 FROM saved_search_collection_values
                                  WHERE saved_search_collection_values.search_name =
                                        saved_search_values.name
                              )
                              OR EXISTS (
                                  SELECT 1
                                  FROM saved_search_collection_values
                                  JOIN json_each(artworks.collections) AS artwork_collection
                                    ON artwork_collection.value =
                                       saved_search_collection_values.name
                                  WHERE saved_search_collection_values.search_name =
                                        saved_search_values.name
                                    AND saved_search_collection_values.source = 'sidecar'
                              )
                          )
                    )
                )
            )
        )
        """,
        (
            text_terms,
            folder_values,
            collection_values,
            saved_search_values,
            favorite,
            favorite,
        ),
    ).fetchone()[0]
    return total


def select_page(
    connection: sqlite3.Connection,
    text_terms: str,
    folder_values: str,
    collection_values: str,
    saved_search_values: str,
    limit: int,
    offset: int,
    favorite: bool | None = None,
    after: CatalogCursor | None = None,
) -> list[sqlite3.Row]:
    """Select one ordered page matching the supplied Active result filters."""
    if after is not None and (
        after.order < 0 or after.order > MAX_CATALOG_ORDER or not after.artwork_id
    ):
        raise ValueError("Invalid keyset cursor")
    cursor_order = after.order if after is not None else None
    cursor_id = after.artwork_id if after is not None else None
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
        ), saved_search_values(name, text_terms, folder_values, collection_values) AS (
            SELECT
                json_extract(value, '$.name'),
                json_extract(value, '$.text_terms'),
                json_extract(value, '$.folder_values'),
                json_extract(value, '$.collection_values')
            FROM json_each(?)
        ), saved_search_text_terms(search_name, term) AS (
            SELECT saved_search_values.name, json_each.value
            FROM saved_search_values, json_each(saved_search_values.text_terms)
        ), saved_search_folder_values(search_name, selected_folder) AS (
            SELECT saved_search_values.name, json_each.value
            FROM saved_search_values, json_each(saved_search_values.folder_values)
        ), saved_search_collection_values(search_name, source, name) AS (
            SELECT
                saved_search_values.name,
                json_extract(json_each.value, '$.source'),
                json_extract(json_each.value, '$.name')
            FROM saved_search_values, json_each(saved_search_values.collection_values)
        )
        SELECT
            id, sha256, relative_path, title, artist, year, tags, collections, favorite,
            width, height, orientation, format, file_size, modified_at, catalog_order
        FROM artworks
        WHERE (? IS NULL OR artworks.favorite = ?)
          AND NOT EXISTS (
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
                WHERE (
                    collection_values.source = 'sidecar'
                    AND EXISTS (
                        SELECT 1
                        FROM json_each(artworks.collections) AS artwork_collection
                        WHERE artwork_collection.value = collection_values.name
                    )
                ) OR (
                    collection_values.source = 'saved-search'
                    AND EXISTS (
                        SELECT 1
                        FROM saved_search_values
                        WHERE saved_search_values.name = collection_values.name
                          AND NOT EXISTS (
                              SELECT 1
                              FROM saved_search_text_terms
                              WHERE saved_search_text_terms.search_name =
                                    saved_search_values.name
                                AND instr(lower(artworks.title), lower(saved_search_text_terms.term)) = 0
                                AND instr(lower(coalesce(artworks.artist, '')), lower(saved_search_text_terms.term)) = 0
                                AND instr(lower(artworks.relative_path), lower(saved_search_text_terms.term)) = 0
                          )
                          AND (
                              NOT EXISTS (
                                  SELECT 1 FROM saved_search_folder_values
                                  WHERE saved_search_folder_values.search_name =
                                        saved_search_values.name
                              )
                              OR EXISTS (
                                  SELECT 1 FROM saved_search_folder_values
                                  WHERE saved_search_folder_values.search_name =
                                        saved_search_values.name
                                AND substr(artworks.relative_path, 1, length(saved_search_folder_values.selected_folder) + 1)
                                    = saved_search_folder_values.selected_folder || '/'
                              )
                          )
                          AND (
                              NOT EXISTS (
                                  SELECT 1 FROM saved_search_collection_values
                                  WHERE saved_search_collection_values.search_name =
                                        saved_search_values.name
                              )
                              OR EXISTS (
                                  SELECT 1
                                  FROM saved_search_collection_values
                                  JOIN json_each(artworks.collections) AS artwork_collection
                                    ON artwork_collection.value =
                                       saved_search_collection_values.name
                                  WHERE saved_search_collection_values.search_name =
                                        saved_search_values.name
                                    AND saved_search_collection_values.source = 'sidecar'
                              )
                          )
                    )
                )
            )
        )
        AND (
            ? IS NULL
            OR catalog_order > ?
            OR (catalog_order = ? AND id > ?)
        )
        ORDER BY catalog_order, id
        LIMIT ? OFFSET ?
        """,
        (
            text_terms,
            folder_values,
            collection_values,
            saved_search_values,
            favorite,
            favorite,
            cursor_order,
            cursor_order,
            cursor_order,
            cursor_id,
            limit,
            offset,
        ),
    ).fetchall()
