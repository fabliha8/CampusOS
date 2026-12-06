import sqlite3
from pathlib import Path

import database


def test_old_submission_schema_is_removed_without_losing_io_rows(tmp_path, monkeypatch):
    database_dir = tmp_path / 'database'
    database_path = database_dir / 'campusos.db'
    monkeypatch.setattr(database, 'DATABASE_DIR', database_dir)
    monkeypatch.setattr(database, 'DATABASE_PATH', database_path)

    # Create a current base database first, then simulate the older schema.
    database.init_db()
    conn = sqlite3.connect(database_path)
    conn.execute('CREATE TABLE submissions (submission_id INTEGER PRIMARY KEY)')
    conn.execute('INSERT INTO submissions(submission_id) VALUES (1)')
    conn.execute('DROP TABLE io_requests')
    conn.execute("""
        CREATE TABLE io_requests (
            request_id INTEGER PRIMARY KEY AUTOINCREMENT,
            submission_id INTEGER,
            file_id INTEGER,
            block_number INTEGER NOT NULL,
            cylinder INTEGER NOT NULL,
            request_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (submission_id) REFERENCES submissions(submission_id),
            FOREIGN KEY (file_id) REFERENCES files(file_id),
            FOREIGN KEY (block_number) REFERENCES disk_blocks(block_number)
        )
    """)
    conn.execute(
        "INSERT INTO io_requests(submission_id,file_id,block_number,cylinder,request_type,status) VALUES (1,NULL,0,0,'read','pending')"
    )
    conn.commit()
    conn.close()

    database.init_db()
    conn = sqlite3.connect(database_path)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    columns = {row[1] for row in conn.execute('PRAGMA table_info(io_requests)')}
    assert 'submissions' not in tables
    assert 'submission_id' not in columns
    assert conn.execute('SELECT COUNT(*) FROM io_requests').fetchone()[0] == 1
    assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
    conn.close()
