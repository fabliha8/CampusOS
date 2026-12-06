import sqlite3
from modules.defragmentation import compact_disk


def make_mixed_allocation_database():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE files (
            file_id INTEGER PRIMARY KEY, file_name TEXT, allocation_type TEXT,
            file_size_blocks INTEGER, starting_block INTEGER, updated_at TEXT
        );
        CREATE TABLE disk_blocks (
            block_number INTEGER PRIMARY KEY, file_id INTEGER, block_type TEXT, next_block INTEGER
        );
        CREATE TABLE file_index_entries (
            entry_id INTEGER PRIMARY KEY AUTOINCREMENT, file_id INTEGER,
            index_block INTEGER, index_position INTEGER, data_block INTEGER
        );
    """)
    conn.executemany(
        "INSERT INTO files VALUES (?,?,?,?,?,CURRENT_TIMESTAMP)",
        [
            (1, "contiguous.txt", "contiguous", 2, 2),
            (2, "linked.txt", "linked", 2, 6),
            (3, "indexed.txt", "indexed", 2, 12),
        ],
    )
    conn.executemany(
        "INSERT INTO disk_blocks VALUES (?,?,?,?)",
        [(i, None, "free", None) for i in range(16)],
    )
    # Contiguous file: blocks 2 -> 3.
    conn.execute("UPDATE disk_blocks SET file_id=1,block_type='data' WHERE block_number IN (2,3)")
    # Linked file: preserve its logical pointer order 6 -> 10.
    conn.execute("UPDATE disk_blocks SET file_id=2,block_type='data',next_block=10 WHERE block_number=6")
    conn.execute("UPDATE disk_blocks SET file_id=2,block_type='data',next_block=NULL WHERE block_number=10")
    # Indexed file: index block 12, data order is 4 then 14 (not physical order).
    conn.execute("UPDATE disk_blocks SET file_id=3,block_type='index' WHERE block_number=12")
    conn.execute("UPDATE disk_blocks SET file_id=3,block_type='data' WHERE block_number IN (4,14)")
    conn.executemany(
        "INSERT INTO file_index_entries(file_id,index_block,index_position,data_block) VALUES(3,12,?,?)",
        [(0,4),(1,14)],
    )
    conn.commit()
    return conn


def test_defragmentation_preserves_allocation_metadata_and_logical_order():
    conn = make_mixed_allocation_database()
    result = compact_disk(conn)

    assert result["allocated_blocks"] == 7
    assert result["moved_blocks"] == 7
    assert conn.execute("SELECT starting_block FROM files WHERE file_id=1").fetchone()[0] == 0
    assert conn.execute("SELECT starting_block FROM files WHERE file_id=2").fetchone()[0] == 2
    assert conn.execute("SELECT next_block FROM disk_blocks WHERE block_number=2").fetchone()[0] == 3
    assert conn.execute("SELECT next_block FROM disk_blocks WHERE block_number=3").fetchone()[0] is None
    assert conn.execute("SELECT starting_block FROM files WHERE file_id=3").fetchone()[0] == 4
    indexed = conn.execute(
        "SELECT index_position,data_block FROM file_index_entries WHERE file_id=3 ORDER BY index_position"
    ).fetchall()
    assert [(row[0],row[1]) for row in indexed] == [(0,5),(1,6)]
    assert conn.execute("SELECT COUNT(*) FROM disk_blocks WHERE file_id IS NULL").fetchone()[0] == 9
    conn.close()


def test_defragmentation_rolls_back_when_linked_chain_is_broken():
    conn = make_mixed_allocation_database()
    conn.execute("UPDATE disk_blocks SET next_block=NULL WHERE block_number=6")
    before = [tuple(row) for row in conn.execute(
        "SELECT block_number,file_id,block_type,next_block FROM disk_blocks ORDER BY block_number"
    )]
    import pytest
    with pytest.raises(ValueError, match='Linked allocation chain is incomplete'):
        compact_disk(conn)
    after = [tuple(row) for row in conn.execute(
        "SELECT block_number,file_id,block_type,next_block FROM disk_blocks ORDER BY block_number"
    )]
    assert after == before
    conn.close()
