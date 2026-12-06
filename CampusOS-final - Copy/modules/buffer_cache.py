"""Educational Least Recently Used (LRU) buffer-cache simulator.

The cache order is always exposed from least-recently-used (LRU) to
most-recently-used (MRU), making every replacement decision explainable.
"""
from collections import OrderedDict


class LRUCache:
    """Simulate a fully-associative LRU cache for virtual disk blocks."""

    def __init__(self, capacity: int):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValueError("Cache capacity must be a positive integer.")
        if capacity > 32:
            raise ValueError("For this visual simulator, cache capacity cannot exceed 32 frames.")

        self.capacity = capacity
        self.entries = OrderedDict()  # oldest/LRU at the beginning, newest/MRU at the end
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self.disk_reads = 0
        self.seen_blocks = set()
        self.compulsory_misses = 0
        self.capacity_misses = 0

    def _recency_state(self):
        blocks = list(self.entries.keys())
        result = []
        for index, block in enumerate(blocks):
            if len(blocks) == 1:
                label = "LRU / MRU"
            elif index == 0:
                label = "LRU"
            elif index == len(blocks) - 1:
                label = "MRU"
            else:
                label = f"RECENCY {index + 1}"
            result.append({"block": block, "position": label, "rank": index + 1})
        return result

    def _snapshot(self):
        total = self.hits + self.misses
        return {
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
            "disk_reads": self.disk_reads,
            "disk_reads_saved": self.hits,
            "hit_percent": round(self.hits / total * 100, 2) if total else 0,
            "miss_percent": round(self.misses / total * 100, 2) if total else 0,
            "cache_fill_percent": round(len(self.entries) / self.capacity * 100, 2),
            "compulsory_misses": self.compulsory_misses,
            "capacity_misses": self.capacity_misses,
        }

    def access(self, block: int):
        if not isinstance(block, int) or isinstance(block, bool) or block < 0:
            raise ValueError("Each requested block must be a non-negative integer.")

        before = list(self.entries.keys())
        was_seen = block in self.seen_blocks
        evicted = None
        lru_before = before[0] if before else None

        if block in self.entries:
            self.hits += 1
            self.entries.move_to_end(block)
            hit = True
            miss_type = None
            status = "HIT"
            explanation = (
                f"Block {block} was already in the buffer cache. The system avoids a disk read. "
                f"Because it was just used, it moves to the MRU (most recently used) end."
            )
            decision = f"Cache hit: move block {block} to MRU."
        else:
            self.misses += 1
            self.disk_reads += 1
            hit = False
            miss_type = "capacity" if was_seen else "compulsory"
            if miss_type == "compulsory":
                self.compulsory_misses += 1
            else:
                self.capacity_misses += 1

            if len(self.entries) >= self.capacity:
                evicted, _ = self.entries.popitem(last=False)
                self.evictions += 1
                explanation = (
                    f"Block {block} is not in cache and all {self.capacity} frames are occupied. "
                    f"Block {evicted} is removed because it is the LRU block (it has gone unused "
                    f"for the longest time). Block {block} is read from disk and inserted as MRU."
                )
                decision = f"Cache miss: evict LRU block {evicted}; load block {block}."
                status = "MISS + EVICTION"
            else:
                explanation = (
                    f"Block {block} is not in cache, so this is a {miss_type} miss. "
                    f"A free frame is available; the block is read from disk and inserted as MRU."
                )
                decision = f"Cache miss: use a free frame for block {block}."
                status = "MISS"
            self.entries[block] = True

        self.seen_blocks.add(block)
        after = list(self.entries.keys())
        snapshot = self._snapshot()
        return {
            "step": self.hits + self.misses,
            "block": block,
            "hit": hit,
            "status": status,
            "miss_type": miss_type,
            "evicted": evicted,
            "lru_before": lru_before,
            "cache_before": before,
            "entries": after,
            "cache_state": self._recency_state(),
            "lru_block": after[0] if after else None,
            "mru_block": after[-1] if after else None,
            "disk_read": not hit,
            "decision": decision,
            "explanation": explanation,
            **snapshot,
        }

    def run(self, requests):
        if not isinstance(requests, list):
            raise ValueError("Requests must be provided as a list of block numbers.")
        if len(requests) > 200:
            raise ValueError("A simulation can contain at most 200 block requests.")
        return [self.access(block) for block in requests]

    def summary(self):
        result = self._snapshot()
        result.update({
            "capacity": self.capacity,
            "total_requests": self.hits + self.misses,
            "unique_blocks": len(self.seen_blocks),
            "entries": list(self.entries.keys()),
            "cache_state": self._recency_state(),
            "utilized_frames": len(self.entries),
            "unused_frames": self.capacity - len(self.entries),
        })
        return result
