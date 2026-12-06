"""Transactional disk compaction that preserves each file's logical block order."""


def _logical_blocks_for_file(conn, file_row, rows_by_number):
    file_id = file_row['file_id']
    allocation_type = file_row['allocation_type']
    owned = [row for row in rows_by_number.values() if row['file_id'] == file_id]
    expected_data = file_row['file_size_blocks']

    if allocation_type == 'contiguous':
        ordered = sorted((row for row in owned if row['block_type'] == 'data'), key=lambda r: r['block_number'])
        is_contiguous = all(
            ordered[index]['block_number'] + 1 == ordered[index + 1]['block_number']
            for index in range(len(ordered) - 1)
        )
        if len(ordered) != expected_data or len(owned) != expected_data or not is_contiguous:
            raise ValueError(f'Contiguous allocation is inconsistent for file {file_id}.')
        return ordered

    if allocation_type == 'linked':
        chain = []
        seen = set()
        block_number = file_row['starting_block']
        while block_number is not None:
            if block_number in seen or block_number not in rows_by_number:
                raise ValueError(f'Linked allocation contains a cycle or missing block for file {file_id}.')
            seen.add(block_number)
            row = rows_by_number[block_number]
            if row['file_id'] != file_id or row['block_type'] != 'data':
                raise ValueError(f'Linked allocation points outside file {file_id}.')
            chain.append(row)
            block_number = row['next_block']
        if len(chain) != expected_data or len(chain) != len(owned):
            raise ValueError(f'Linked allocation chain is incomplete for file {file_id}; compaction was cancelled.')
        return chain

    if allocation_type == 'indexed':
        index_blocks = [row for row in owned if row['block_type'] == 'index']
        if len(index_blocks) != 1:
            raise ValueError(f'Indexed allocation must have exactly one index block for file {file_id}.')
        index_block = index_blocks[0]
        entries = conn.execute(
            'SELECT index_block, data_block FROM file_index_entries WHERE file_id=? ORDER BY index_position',
            (file_id,),
        ).fetchall()
        if any(entry['index_block'] != index_block['block_number'] for entry in entries):
            raise ValueError(f'Indexed allocation has inconsistent index references for file {file_id}.')
        data_rows = []
        for entry in entries:
            block = rows_by_number.get(entry['data_block'])
            if block is None or block['file_id'] != file_id or block['block_type'] != 'data':
                raise ValueError(f'Indexed allocation points to a missing data block for file {file_id}.')
            data_rows.append(block)
        if len(data_rows) != expected_data or len(owned) != expected_data + 1:
            raise ValueError(f'Indexed allocation is incomplete for file {file_id}; compaction was cancelled.')
        return [index_block] + data_rows

    raise ValueError(f'Unknown allocation type for file {file_id}: {allocation_type}.')


def compact_disk(conn):
    """Compact allocated blocks to the start of the disk.

    The operation runs inside a savepoint. It returns only blocks that actually
    moved, along with a complete old-to-new mapping and human-readable move rows.
    File order, linked chains, and indexed data-entry order are preserved.
    """
    conn.execute('SAVEPOINT compact_disk')
    try:
        rows = conn.execute(
            'SELECT block_number,file_id,block_type,next_block FROM disk_blocks ORDER BY block_number'
        ).fetchall()
        rows_by_number = {row['block_number']: row for row in rows}
        files = conn.execute(
            'SELECT file_id,file_name,allocation_type,file_size_blocks,starting_block '
            'FROM files WHERE file_id IS NOT NULL ORDER BY file_id'
        ).fetchall()

        owned_ids = {row['file_id'] for row in rows if row['file_id'] is not None}
        known_ids = {file['file_id'] for file in files}
        if owned_ids - known_ids:
            raise ValueError('The disk contains blocks owned by missing files; compaction was cancelled.')

        ordered_by_file = []
        old_to_new = {}
        cursor = 0
        for file_row in files:
            logical_blocks = _logical_blocks_for_file(conn, file_row, rows_by_number)
            ordered_by_file.append((file_row, logical_blocks))
            for logical_position, row in enumerate(logical_blocks):
                old_to_new[row['block_number']] = cursor
                cursor += 1

        moves = []
        for file_row, logical_blocks in ordered_by_file:
            for logical_position, row in enumerate(logical_blocks):
                new_number = old_to_new[row['block_number']]
                if new_number != row['block_number']:
                    moves.append({
                        'file_id': file_row['file_id'],
                        'file_name': file_row['file_name'],
                        'block_type': row['block_type'],
                        'logical_position': logical_position + 1,
                        'old_block': row['block_number'],
                        'new_block': new_number,
                    })

        # Clear the physical layout before writing the new one.
        conn.execute("UPDATE disk_blocks SET file_id=NULL, block_type='free', next_block=NULL")
        conn.execute('DELETE FROM file_index_entries')

        for file_row, logical_blocks in ordered_by_file:
            file_id = file_row['file_id']
            allocation_type = file_row['allocation_type']
            new_blocks = [old_to_new[row['block_number']] for row in logical_blocks]

            if allocation_type == 'indexed':
                index_block = new_blocks[0]
                data_blocks = new_blocks[1:]
                conn.execute(
                    "UPDATE disk_blocks SET file_id=?,block_type='index',next_block=NULL WHERE block_number=?",
                    (file_id, index_block),
                )
                for position, block_number in enumerate(data_blocks):
                    conn.execute(
                        "UPDATE disk_blocks SET file_id=?,block_type='data',next_block=NULL WHERE block_number=?",
                        (file_id, block_number),
                    )
                    conn.execute(
                        'INSERT INTO file_index_entries(file_id,index_block,index_position,data_block) VALUES(?,?,?,?)',
                        (file_id, index_block, position, block_number),
                    )
                new_start = index_block
            else:
                for position, block_number in enumerate(new_blocks):
                    next_block = new_blocks[position + 1] if allocation_type == 'linked' and position + 1 < len(new_blocks) else None
                    conn.execute(
                        "UPDATE disk_blocks SET file_id=?,block_type='data',next_block=? WHERE block_number=?",
                        (file_id, next_block, block_number),
                    )
                new_start = new_blocks[0] if new_blocks else None

            conn.execute(
                'UPDATE files SET starting_block=?,updated_at=CURRENT_TIMESTAMP WHERE file_id=?',
                (new_start, file_id),
            )

        conn.execute('RELEASE SAVEPOINT compact_disk')
        return {
            'moved_blocks': len(moves),
            'allocated_blocks': len(old_to_new),
            'mapping': old_to_new,
            'moves': moves,
        }
    except Exception:
        conn.execute('ROLLBACK TO SAVEPOINT compact_disk')
        conn.execute('RELEASE SAVEPOINT compact_disk')
        raise
