
def calculate_head_movement(sequence):
    """Calculate total disk head movement."""
    total = 0

    for i in range(1, len(sequence)):
        total += abs(sequence[i] - sequence[i - 1])

    return total


def fcfs(requests, head):
    sequence = [head] + requests[:]

    return sequence


def sstf(requests, head):
    pending = requests[:]
    sequence = [head]
    current = head

    while pending:
        nearest = min(
            pending,
            key=lambda request: abs(request - current)
        )

        sequence.append(nearest)
        pending.remove(nearest)
        current = nearest

    return sequence


def scan(requests, head, disk_size, direction="right"):
    if not requests:
        return [head]
    pending = sorted(requests)
    left = [r for r in pending if r < head]
    right = [r for r in pending if r >= head]

    sequence = [head]

    if direction == "right":
        sequence.extend(right)
        if sequence[-1] != disk_size - 1:
            sequence.append(disk_size - 1)
        sequence.extend(reversed(left))

    else:
        sequence.extend(reversed(left))
        if sequence[-1] != 0:
            sequence.append(0)
        sequence.extend(right)

    return sequence


def c_scan(requests, head, disk_size, direction="right"):
    if not requests:
        return [head]
    pending = sorted(requests)
    left = [r for r in pending if r < head]
    right = [r for r in pending if r >= head]

    sequence = [head]

    if direction == "right":
        sequence.extend(right)

        if sequence[-1] != disk_size - 1:
            sequence.append(disk_size - 1)

        if left:
            sequence.append(0)
            sequence.extend(left)

    else:
        sequence.extend(reversed(left))

        if sequence[-1] != 0:
            sequence.append(0)

        if right:
            sequence.append(disk_size - 1)
            sequence.extend(reversed(right))

    return sequence


def look(requests, head, direction="right"):
    pending = sorted(requests)
    left = [r for r in pending if r < head]
    right = [r for r in pending if r >= head]

    sequence = [head]

    if direction == "right":
        sequence.extend(right)
        sequence.extend(reversed(left))
    else:
        sequence.extend(reversed(left))
        sequence.extend(right)

    return sequence



def run_scheduling(
    algorithm,
    requests,
    head,
    disk_size,
    direction="right"
):
    # Normalize algorithm name
    algorithm = algorithm.strip().lower().replace("-", "_")

    if disk_size <= 0:
        raise ValueError("Disk size must be positive.")

    if not 0 <= head < disk_size:
        raise ValueError("Invalid initial head position.")

    if any(not isinstance(r, int) or r < 0 or r >= disk_size
           for r in requests):
        raise ValueError("Invalid disk request position.")

    if direction not in ("left", "right"):
        raise ValueError("Direction must be left or right.")

    algorithms = {
        "fcfs": lambda: fcfs(requests, head),
        "sstf": lambda: sstf(requests, head),
        "scan": lambda: scan(requests, head, disk_size, direction),
        "c_scan": lambda: c_scan(requests, head, disk_size, direction),
        "look": lambda: look(requests, head, direction)
    }

    if algorithm not in algorithms:
        raise ValueError("Unknown scheduling algorithm.")

    sequence = algorithms[algorithm]()
    movement = calculate_head_movement(sequence)

    return {
        "algorithm": algorithm.upper(),
        "sequence": sequence,
        "total_head_movement": movement,
        "average_head_movement": (
            movement / len(requests) if requests else 0
        )
    }
