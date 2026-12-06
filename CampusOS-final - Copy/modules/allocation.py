
"""
CampusOS - File Allocation Algorithms

Implements:
1. Contiguous Allocation
2. Linked Allocation
3. Indexed Allocation

Includes database integration for allocating
and releasing virtual disk blocks.
"""


# -------------------------------------------------
# VALIDATION
# -------------------------------------------------

def _validate_input(free_blocks, file_size):
    """Validate available blocks and requested file size."""

    if not isinstance(file_size, int) or isinstance(file_size, bool):
        raise ValueError("File size must be a positive integer.")

    if file_size <= 0:
        raise ValueError("File size must be greater than zero.")

    try:
        blocks = sorted(set(free_blocks))
    except (TypeError, ValueError):
        raise ValueError("Invalid free block list.")

    if any(
        not isinstance(block, int)
        or isinstance(block, bool)
        or block < 0
        for block in blocks
    ):
        raise ValueError("Block numbers must be non-negative integers.")

    return blocks


# -------------------------------------------------
# SPREAD BLOCK SELECTION
# -------------------------------------------------

def _select_spread_blocks(blocks, count):
    """
    Select blocks distributed across the available disk space.

    Example:
    blocks = [0, 1, 2, ..., 199]
    count = 3

    Result is approximately:
    [0, 100, 199]

    This makes Linked and Indexed allocation
    visually distinguishable from Contiguous allocation.
    """

    if count <= 0:
        return []

    if len(blocks) < count:
        raise ValueError("Not enough free disk space.")

    if count == 1:
        return [blocks[0]]

    last_index = len(blocks) - 1

    selected = []

    for i in range(count):
        index = round(i * last_index / (count - 1))
        selected.append(blocks[index])

    return selected


# -------------------------------------------------
# 1. CONTIGUOUS ALLOCATION
# -------------------------------------------------

def allocate_contiguous(free_blocks, file_size):
    """
    Allocate consecutive blocks using First Fit.
    """

    blocks = _validate_input(free_blocks, file_size)

    if len(blocks) < file_size:
        raise ValueError("Not enough free disk space.")

    for start in range(len(blocks) - file_size + 1):

        selected = blocks[start:start + file_size]

        if all(
            selected[i] + 1 == selected[i + 1]
            for i in range(len(selected) - 1)
        ):
            return {
                "allocation_type": "contiguous",
                "blocks": selected,
                "starting_block": selected[0],
                "data_blocks": selected,
                "index_block": None,
                "next_links": [],
                "index_entries": []
            }

    raise ValueError(
        "No contiguous free space available. "
        "External fragmentation may exist."
    )


# -------------------------------------------------
# 2. LINKED ALLOCATION
# -------------------------------------------------

def allocate_linked(free_blocks, file_size):
    """
    Allocate non-consecutive blocks and connect them
    through linked pointers.

    Example:
    200 free blocks, file size 3

    Possible result:
    0 -> 100 -> 199 -> EOF

    The actual block numbers depend on available blocks.
    """

    blocks = _validate_input(free_blocks, file_size)

    if len(blocks) < file_size:
        raise ValueError("Not enough free disk space.")

    # Select blocks distributed across available space
    selected = _select_spread_blocks(blocks, file_size)

    next_links = []

    for i in range(len(selected) - 1):
        next_links.append({
            "block": selected[i],
            "next_block": selected[i + 1]
        })

    # Last block points to EOF
    next_links.append({
        "block": selected[-1],
        "next_block": None
    })

    return {
        "allocation_type": "linked",
        "blocks": selected,
        "starting_block": selected[0],
        "data_blocks": selected,
        "index_block": None,
        "next_links": next_links,
        "index_entries": []
    }


# -------------------------------------------------
# 3. INDEXED ALLOCATION
# -------------------------------------------------

def allocate_indexed(free_blocks, file_size):
    """
    Allocate one index block and the required data blocks.

    The index block stores references to all data blocks.

    Total required blocks = file_size + 1.
    """

    blocks = _validate_input(free_blocks, file_size)

    required_blocks = file_size + 1

    if len(blocks) < required_blocks:
        raise ValueError(
            "Not enough free disk space for data and index blocks."
        )

    # Reserve the first available block as index block
    index_block = blocks[0]

    # Remaining blocks are candidates for file data
    available_data_blocks = blocks[1:]

    # Distribute data blocks across available disk space
    data_blocks = _select_spread_blocks(
        available_data_blocks,
        file_size
    )

    index_entries = [
        {
            "index_position": position,
            "data_block": block
        }
        for position, block in enumerate(data_blocks)
    ]

    return {
        "allocation_type": "indexed",
        "blocks": [index_block] + data_blocks,
        "starting_block": index_block,
        "data_blocks": data_blocks,
        "index_block": index_block,
        "index_entries": index_entries,
        "next_links": []
    }


# -------------------------------------------------
# 4. COMMON ALLOCATION FUNCTION
# -------------------------------------------------

def allocate_blocks(free_blocks, file_size, allocation_type):
    """Select the appropriate allocation algorithm."""

    algorithms = {
        "contiguous": allocate_contiguous,
        "linked": allocate_linked,
        "indexed": allocate_indexed
    }

    allocation_type = str(allocation_type).strip().lower()

    if allocation_type not in algorithms:
        raise ValueError("Invalid allocation method.")

    return algorithms[allocation_type](
        free_blocks,
        file_size
    )


# =================================================
# 5. DATABASE INTEGRATION
# =================================================

def allocate_file_blocks(conn, file_id):
    """
    Allocate actual virtual disk blocks for an existing file.

    The file record must already exist in the files table.
    This function does not commit the transaction.
    """

    conn.execute("SAVEPOINT file_allocation")

    try:
        file = conn.execute("""
            SELECT file_id, file_size_blocks, allocation_type
            FROM files
            WHERE file_id = ?
        """, (file_id,)).fetchone()

        if file is None:
            raise ValueError("File not found.")

        existing = conn.execute("""
            SELECT COUNT(*) AS total
            FROM disk_blocks
            WHERE file_id = ?
        """, (file_id,)).fetchone()

        if existing["total"] > 0:
            raise ValueError(
                "Blocks are already allocated to this file."
            )

        free_rows = conn.execute("""
            SELECT block_number
            FROM disk_blocks
            WHERE block_type = 'free'
              AND file_id IS NULL
            ORDER BY block_number
        """).fetchall()

        free_blocks = [
            row["block_number"] for row in free_rows
        ]

        result = allocate_blocks(
            free_blocks,
            file["file_size_blocks"],
            file["allocation_type"]
        )

        # Allocate selected blocks
        for block in result["blocks"]:

            block_type = (
                "index"
                if block == result["index_block"]
                and result["index_block"] is not None
                else "data"
            )

            next_block = None

            if result["allocation_type"] == "linked":
                for link in result["next_links"]:
                    if link["block"] == block:
                        next_block = link["next_block"]
                        break

            cursor = conn.execute("""
                UPDATE disk_blocks
                SET file_id = ?,
                    block_type = ?,
                    next_block = ?
                WHERE block_number = ?
                  AND block_type = 'free'
                  AND file_id IS NULL
            """, (
                file_id,
                block_type,
                next_block,
                block
            ))

            if cursor.rowcount != 1:
                raise ValueError(
                    f"Block {block} is no longer available."
                )

        # Save Indexed Allocation mappings
        if result["allocation_type"] == "indexed":

            conn.executemany("""
                INSERT INTO file_index_entries
                (file_id, index_block, index_position, data_block)
                VALUES (?, ?, ?, ?)
            """, [
                (
                    file_id,
                    result["index_block"],
                    entry["index_position"],
                    entry["data_block"]
                )
                for entry in result["index_entries"]
            ])

        # Update file starting block
        conn.execute("""
            UPDATE files
            SET starting_block = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE file_id = ?
        """, (
            result["starting_block"],
            file_id
        ))

        conn.execute("RELEASE SAVEPOINT file_allocation")

        return result

    except Exception:
        conn.execute("ROLLBACK TO SAVEPOINT file_allocation")
        conn.execute("RELEASE SAVEPOINT file_allocation")
        raise


# =================================================
# 6. RELEASE FILE BLOCKS
# =================================================

def release_file_blocks(conn, file_id):
    """
    Release all blocks allocated to a file.

    The file record is not deleted here.
    """

    conn.execute("SAVEPOINT release_file_blocks")

    try:
        file = conn.execute("""
            SELECT file_id
            FROM files
            WHERE file_id = ?
        """, (file_id,)).fetchone()

        if file is None:
            raise ValueError("File not found.")

        rows = conn.execute("""
            SELECT block_number
            FROM disk_blocks
            WHERE file_id = ?
            ORDER BY block_number
        """, (file_id,)).fetchall()

        released_blocks = [
            row["block_number"] for row in rows
        ]

        conn.execute("""
            DELETE FROM file_index_entries
            WHERE file_id = ?
        """, (file_id,))

        conn.execute("""
            UPDATE disk_blocks
            SET file_id = NULL,
                block_type = 'free',
                next_block = NULL
            WHERE file_id = ?
        """, (file_id,))

        conn.execute("""
            UPDATE files
            SET starting_block = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE file_id = ?
        """, (file_id,))

        conn.execute("RELEASE SAVEPOINT release_file_blocks")

        return released_blocks

    except Exception:
        conn.execute("ROLLBACK TO SAVEPOINT release_file_blocks")
        conn.execute("RELEASE SAVEPOINT release_file_blocks")
        raise
