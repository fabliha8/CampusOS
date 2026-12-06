
def map_blocks_to_cylinders(
    block_numbers,
    blocks_per_cylinder=10,
    disk_size=200
):
    """
    Convert disk block numbers into cylinder numbers.
    """

    if not isinstance(blocks_per_cylinder, int) or blocks_per_cylinder <= 0:
        raise ValueError("Blocks per cylinder must be a positive integer.")

    if not isinstance(disk_size, int) or disk_size <= 0:
        raise ValueError("Disk size must be a positive integer.")

    if not isinstance(block_numbers, list):
        raise ValueError("Block numbers must be provided as a list.")

    mapping = []

    for block in block_numbers:

        if isinstance(block, bool) or not isinstance(block, int):
            raise ValueError(f"Invalid block number: {block}")

        if block < 0 or block >= disk_size:
            raise ValueError(f"Block {block} is outside the disk range.")

        cylinder = block // blocks_per_cylinder

        mapping.append({
            "block": block,
            "cylinder": cylinder
        })

    return {
        "mapping": mapping,
        "total_blocks": len(mapping),
        "unique_cylinders": sorted(
            set(item["cylinder"] for item in mapping)
        ),
        "total_cylinders": (
            disk_size + blocks_per_cylinder - 1
        ) // blocks_per_cylinder
    }
