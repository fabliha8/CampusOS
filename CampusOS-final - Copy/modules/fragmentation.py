"""Explainable free-space and external-fragmentation analysis for CampusOS."""


def analyze_fragmentation(blocks, requested_blocks=None):
    """Analyze a virtual disk represented by ordered block dictionaries.

    A block is considered free only when ``block_type == 'free'`` and its
    ``file_id`` is NULL/None.  The external-fragmentation percentage used
    here is an educational indicator: 100 * (1 - largest_free_run / all_free).
    It describes how much free capacity is outside the largest usable run; it
    is not a hardware measurement.
    """
    ordered = sorted((dict(block) for block in blocks), key=lambda b: b['block_number'])
    free_runs = []
    current = []
    previous_number = None

    for block in ordered:
        is_free = block.get('block_type') == 'free' and block.get('file_id') is None
        number = block['block_number']
        if is_free:
            if current and previous_number is not None and number != previous_number + 1:
                free_runs.append(current)
                current = []
            current.append(number)
        elif current:
            free_runs.append(current)
            current = []
        previous_number = number

    if current:
        free_runs.append(current)

    free_count = sum(len(run) for run in free_runs)
    total = len(ordered)
    used_count = total - free_count
    largest = max((len(run) for run in free_runs), default=0)
    region_count = len(free_runs)
    fragmentation = round((1 - largest / free_count) * 100, 2) if free_count else 0.0

    regions = [
        {
            'region': index + 1,
            'start': run[0],
            'end': run[-1],
            'size': len(run),
            'share_of_free_space_percent': round(len(run) / free_count * 100, 2) if free_count else 0.0,
            'is_largest': len(run) == largest and largest > 0,
        }
        for index, run in enumerate(free_runs)
    ]

    if free_count == 0:
        severity = 'No free space'
        interpretation = 'The disk has no free blocks, so no new file can be allocated.'
    elif region_count <= 1:
        severity = 'No external fragmentation'
        interpretation = 'All free blocks are in one continuous region. Contiguous allocation can use the full free capacity.'
    elif fragmentation < 25:
        severity = 'Low'
        interpretation = 'Most free capacity is still concentrated in the largest region, but some free space is separated into smaller gaps.'
    elif fragmentation < 50:
        severity = 'Moderate'
        interpretation = 'Free capacity is split across several regions. A large contiguous file may fail even when total free space looks sufficient.'
    else:
        severity = 'High'
        interpretation = 'Free capacity is heavily scattered. Contiguous allocation is likely to fail for larger files.'

    result = {
        'total_blocks': total,
        'used_blocks': used_count,
        'free_blocks': free_count,
        'utilization_percent': round(used_count / total * 100, 2) if total else 0.0,
        'free_regions': regions,
        'free_region_count': region_count,
        'largest_contiguous_free_region': largest,
        'external_fragmentation_percent': fragmentation,
        'fragmented_free_blocks': max(0, free_count - largest),
        'severity': severity,
        'interpretation': interpretation,
        'formula': '100 × (1 − largest contiguous free region ÷ total free blocks)',
        'block_map': [
            {
                'block_number': block['block_number'],
                'file_id': block.get('file_id'),
                'block_type': block.get('block_type', 'free'),
            }
            for block in ordered
        ],
    }

    if requested_blocks is not None:
        if not isinstance(requested_blocks, int) or isinstance(requested_blocks, bool) or requested_blocks <= 0:
            raise ValueError('Requested file size must be a positive integer.')
        enough_total = free_count >= requested_blocks
        enough_contiguous = largest >= requested_blocks
        if enough_contiguous:
            outcome = 'success'
            explanation = f'A {requested_blocks}-block file can fit in the largest free region ({largest} blocks).'
        elif enough_total:
            outcome = 'blocked_by_external_fragmentation'
            explanation = (
                f'There are {free_count} free blocks in total, but the largest continuous region is '
                f'only {largest} blocks. The requested {requested_blocks}-block file cannot fit contiguously.'
            )
        else:
            outcome = 'insufficient_total_space'
            explanation = (
                f'The disk has only {free_count} free blocks, fewer than the {requested_blocks} required. '
                'Defragmentation cannot create additional capacity.'
            )
        result['allocation_check'] = {
            'requested_blocks': requested_blocks,
            'enough_total_free_space': enough_total,
            'largest_region_is_enough': enough_contiguous,
            'can_allocate_contiguous': enough_contiguous,
            'outcome': outcome,
            'explanation': explanation,
            'shortfall_from_largest_region': max(0, requested_blocks - largest),
        }

    return result
