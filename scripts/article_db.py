#!/usr/bin/env python3
"""SQLite storage for visited news articles to avoid redundant web requests."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
from urllib.parse import urlsplit

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / 'data' / 'articles.db'


def resolve_db_path(db_path=None):
    target = Path(db_path or os.environ.get('ARTICLES_DB_PATH') or DEFAULT_DB_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def connect_db(db_path=None):
    path = resolve_db_path(db_path)
    conn = sqlite3.connect(str(path), timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS articles (
            url TEXT PRIMARY KEY,
            final_url TEXT NOT NULL,
            source_host TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_accessed_at TEXT NOT NULL,
            hit_count INTEGER NOT NULL DEFAULT 1
        )
        '''
    )
    conn.execute('CREATE INDEX IF NOT EXISTS idx_articles_final_url ON articles(final_url)')
    return closing(conn)


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def row_to_dict(row, cached=True):
    return {
        'url': row['url'],
        'finalUrl': row['final_url'],
        'sourceHost': row['source_host'],
        'title': row['title'],
        'body': row['body'],
        'createdAt': row['created_at'],
        'updatedAt': row['updated_at'],
        'lastAccessedAt': row['last_accessed_at'],
        'hitCount': int(row['hit_count']),
        'cached': cached,
    }


def get_article(url, db_path=None):
    if not url or not isinstance(url, str):
        return None
    with connect_db(db_path) as conn:
        row = conn.execute(
            'SELECT * FROM articles WHERE url = ? OR final_url = ? LIMIT 1',
            (url, url),
        ).fetchone()
        if row is None or not row['body'].strip():
            return None
        accessed = now_iso()
        conn.execute(
            'UPDATE articles SET hit_count = hit_count + 1, last_accessed_at = ? WHERE url = ?',
            (accessed, row['url']),
        )
        conn.commit()
        updated = conn.execute('SELECT * FROM articles WHERE url = ?', (row['url'],)).fetchone()
        return row_to_dict(updated, cached=True)


def save_article(record, db_path=None):
    url = (record.get('url') or '').strip()
    final_url = (record.get('finalUrl') or url).strip()
    title = (record.get('title') or '').strip()
    body = (record.get('body') or '').strip()
    if not url or not body:
        return None
    source_host = (urlsplit(final_url).hostname or urlsplit(url).hostname or '').lower()
    timestamp = now_iso()
    with connect_db(db_path) as conn:
        existing = conn.execute('SELECT created_at, hit_count FROM articles WHERE url = ?', (url,)).fetchone()
        created_at = existing['created_at'] if existing else timestamp
        hit_count = int(existing['hit_count']) if existing else 1
        conn.execute(
            '''
            INSERT INTO articles (
                url, final_url, source_host, title, body,
                created_at, updated_at, last_accessed_at, hit_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
                final_url = excluded.final_url,
                source_host = excluded.source_host,
                title = excluded.title,
                body = excluded.body,
                updated_at = excluded.updated_at,
                last_accessed_at = excluded.last_accessed_at
            ''',
            (url, final_url, source_host, title, body, created_at, timestamp, timestamp, hit_count),
        )
        conn.commit()
        saved = conn.execute('SELECT * FROM articles WHERE url = ?', (url,)).fetchone()
        return row_to_dict(saved, cached=False)


def get_stats(db_path=None):
    with connect_db(db_path) as conn:
        summary = conn.execute(
            '''
            SELECT
                COUNT(*) AS total_articles,
                COALESCE(SUM(hit_count), 0) AS total_reads,
                COALESCE(SUM(hit_count - 1), 0) AS web_requests_saved
            FROM articles
            '''
        ).fetchone()
        recent = conn.execute(
            '''
            SELECT url, final_url, source_host, title, created_at, last_accessed_at, hit_count, LENGTH(body) AS body_length
            FROM articles
            ORDER BY last_accessed_at DESC
            LIMIT 20
            '''
        ).fetchall()
        return {
            'totalArticles': int(summary['total_articles']),
            'totalReads': int(summary['total_reads']),
            'webRequestsSaved': int(summary['web_requests_saved']),
            'articles': [dict(row) for row in recent],
        }


def main():
    if len(sys.argv) < 2:
        raise ValueError('Usage: article_db.py <get|put|stats> [arg]')
    action = sys.argv[1]
    if action == 'get':
        if len(sys.argv) != 3:
            raise ValueError('Se requiere una URL')
        result = get_article(sys.argv[2])
        print(json.dumps(result, ensure_ascii=True))
    elif action == 'put':
        payload = json.loads(sys.stdin.read())
        result = save_article(payload)
        print(json.dumps(result, ensure_ascii=True))
    elif action == 'stats':
        print(json.dumps(get_stats(), ensure_ascii=False, indent=2))
    else:
        raise ValueError(f'Accion no soportada: {action}')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Error de base de datos: {type(error).__name__}: {error}', file=sys.stderr)
        sys.exit(1)
