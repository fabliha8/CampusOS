
from database import get_db_connection
from modules.block_mapping import map_blocks_to_cylinders


def get_student_root_directories():
    """Return all student root folders."""
    conn = get_db_connection()

    try:
        rows = conn.execute("""
            SELECT
                d.directory_id,
                d.directory_name,
                d.student_id,
                s.student_code,
                s.full_name
            FROM directories AS d
            INNER JOIN students AS s
                ON s.student_id = d.student_id
            WHERE d.course_id IS NULL
              AND d.parent_directory_id IS NULL
            ORDER BY s.student_code
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_directory_contents(directory_id):
    """Return one directory, its child folders and files."""
    conn = get_db_connection()

    try:
        directory = conn.execute("""
            SELECT
                d.directory_id,
                d.directory_name,
                d.student_id,
                d.course_id,
                d.parent_directory_id,
                s.student_code,
                s.full_name,
                c.course_code,
                c.course_name
            FROM directories AS d
            INNER JOIN students AS s
                ON s.student_id = d.student_id
            LEFT JOIN courses AS c
                ON c.course_id = d.course_id
            WHERE d.directory_id = ?
        """, (directory_id,)).fetchone()

        if directory is None:
            return None

        folders = conn.execute("""
            SELECT
                directory_id,
                directory_name,
                course_id,
                parent_directory_id
            FROM directories
            WHERE parent_directory_id = ?
            ORDER BY directory_name
        """, (directory_id,)).fetchall()

        files = conn.execute("""
            SELECT
                file_id,
                file_name,
                file_size_blocks,
                allocation_type,
                starting_block,
                created_at,
                updated_at
            FROM files
            WHERE directory_id = ?
            ORDER BY file_name
        """, (directory_id,)).fetchall()

        return {
            "directory": dict(directory),
            "folders": [dict(folder) for folder in folders],
            "files": [dict(file) for file in files]
        }

    finally:
        conn.close()


def get_filesystem_summary():
    """Return basic virtual file-system statistics."""
    conn = get_db_connection()

    try:
        student_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM students
        """).fetchone()["total"]

        folder_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM directories
        """).fetchone()["total"]

        file_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM files
        """).fetchone()["total"]

        return {
            "students": student_count,
            "folders": folder_count,
            "files": file_count
        }

    finally:
        conn.close()


def create_file(directory_id, file_name, file_size_blocks, allocation_type):
    """Create a virtual file and allocate its disk blocks."""

    from modules.allocation import allocate_file_blocks

    file_name = str(file_name).strip()
    allocation_type = str(allocation_type).strip().lower()

    if not file_name:
        raise ValueError("File name cannot be empty.")

    if allocation_type not in ("contiguous", "linked", "indexed"):
        raise ValueError("Invalid allocation method.")

    try:
        file_size_blocks = int(file_size_blocks)
    except (TypeError, ValueError):
        raise ValueError("File size must be a valid integer.")

    if file_size_blocks <= 0:
        raise ValueError("File size must be greater than zero.")

    conn = get_db_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        # Check whether the directory exists.
        directory = conn.execute("""
            SELECT student_id, course_id
            FROM directories
            WHERE directory_id = ?
        """, (directory_id,)).fetchone()

        if directory is None:
            raise ValueError("Directory not found.")

        # Prevent duplicate file names in the same directory.
        duplicate = conn.execute("""
            SELECT file_id
            FROM files
            WHERE directory_id = ?
              AND file_name = ? COLLATE NOCASE
        """, (directory_id, file_name)).fetchone()

        if duplicate:
            raise ValueError("A file with this name already exists.")

        # Check available blocks.
        free_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM disk_blocks
            WHERE block_type = 'free'
              AND file_id IS NULL
        """).fetchone()["total"]

        required_blocks = file_size_blocks

        # Indexed allocation needs one extra index block.
        if allocation_type == "indexed":
            required_blocks += 1

        if required_blocks > free_count:
            raise ValueError(
                f"Not enough free blocks. Required: {required_blocks}, "
                f"Available: {free_count}."
            )

        # Insert file metadata.
        cursor = conn.execute("""
            INSERT INTO files (
                student_id,
                course_id,
                directory_id,
                file_name,
                file_size_blocks,
                allocation_type
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            directory["student_id"],
            directory["course_id"],
            directory_id,
            file_name,
            file_size_blocks,
            allocation_type
        ))

        file_id = cursor.lastrowid

        # Allocate disk blocks.
        allocation_result = allocate_file_blocks(conn, file_id)

        # Get virtual disk information.
        disk_info = conn.execute("""
            SELECT
                COUNT(*) AS total_blocks,
                MAX(block_number) AS max_block
            FROM disk_blocks
        """).fetchone()

        if (
            disk_info["total_blocks"] == 0
            or disk_info["max_block"] is None
        ):
            raise ValueError("Virtual disk is empty.")

        disk_size = disk_info["max_block"] + 1

        # Use the configured virtual-disk geometry for block-to-cylinder mapping.
        config = conn.execute("SELECT blocks_per_cylinder FROM disk_config WHERE config_id=1").fetchone()
        blocks_per_cylinder = config["blocks_per_cylinder"] if config else 10
        mapping_result = map_blocks_to_cylinders(
            block_numbers=allocation_result["blocks"],
            blocks_per_cylinder=blocks_per_cylinder,
            disk_size=disk_size
        )

        conn.commit()

        return {
            "file_id": file_id,
            "file_name": file_name,
            "file_size_blocks": file_size_blocks,
            "allocation_type": allocation_type,
            "allocation": allocation_result,
            "block_mapping": mapping_result
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_file_details(file_id):
    """Return file metadata and its allocated disk blocks."""

    conn = get_db_connection()

    try:
        file = conn.execute("""
            SELECT
                f.*,
                s.student_code,
                s.full_name,
                c.course_code,
                c.course_name,
                d.directory_name
            FROM files AS f
            INNER JOIN students AS s
                ON s.student_id = f.student_id
            LEFT JOIN courses AS c
                ON c.course_id = f.course_id
            LEFT JOIN directories AS d
                ON d.directory_id = f.directory_id
            WHERE f.file_id = ?
        """, (file_id,)).fetchone()

        if file is None:
            return None

        blocks = conn.execute("""
            SELECT
                block_number,
                block_type,
                next_block
            FROM disk_blocks
            WHERE file_id = ?
            ORDER BY block_number
        """, (file_id,)).fetchall()

        index_entries = conn.execute("""
            SELECT
                index_position,
                data_block
            FROM file_index_entries
            WHERE file_id = ?
            ORDER BY index_position
        """, (file_id,)).fetchall()

        # Get virtual disk information.
        disk_info = conn.execute("""
            SELECT
                COUNT(*) AS total_blocks,
                MAX(block_number) AS max_block
            FROM disk_blocks
        """).fetchone()

        if (
            disk_info["total_blocks"] == 0
            or disk_info["max_block"] is None
        ):
            raise ValueError("Virtual disk is empty.")

        disk_size = disk_info["max_block"] + 1

        # Generate automatic block-to-cylinder mapping.
        block_mapping = map_blocks_to_cylinders(
            block_numbers=[
                block["block_number"] for block in blocks
            ],
            blocks_per_cylinder=10,
            disk_size=disk_size
        )

        return {
            "file": dict(file),
            "blocks": [dict(block) for block in blocks],
            "index_entries": [
                dict(entry) for entry in index_entries
            ],
            "block_mapping": block_mapping
        }

    finally:
        conn.close()


def delete_file(file_id):
    """Release allocated blocks and delete a virtual file."""

    from modules.allocation import release_file_blocks

    conn = get_db_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        file = conn.execute("""
            SELECT file_id, file_name
            FROM files
            WHERE file_id = ?
        """, (file_id,)).fetchone()

        if file is None:
            raise ValueError("File not found.")

        # Do not delete files referenced by pending or historical I/O requests.
        request_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM io_requests
            WHERE file_id = ?
        """, (file_id,)).fetchone()["total"]

        if request_count > 0:
            raise ValueError(
                "This file is linked to an I/O request and cannot be deleted."
            )

        # Release all allocated blocks first.
        released_blocks = release_file_blocks(conn, file_id)

        # Delete the file record.
        conn.execute("""
            DELETE FROM files
            WHERE file_id = ?
        """, (file_id,))

        conn.commit()

        return {
            "file_id": file_id,
            "file_name": file["file_name"],
            "released_blocks": released_blocks
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
