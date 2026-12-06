import pytest

from modules.buffer_cache import LRUCache


def test_lru_hit_refreshes_recency_before_replacement():
    cache = LRUCache(2)
    cache.access(1)
    cache.access(2)
    hit = cache.access(1)
    assert hit['hit'] is True
    assert hit['entries'] == [2, 1]  # 2 is now LRU; 1 is MRU
    replaced = cache.access(3)
    assert replaced['evicted'] == 2
    assert replaced['entries'] == [1, 3]
    assert replaced['hits'] == 1
    assert replaced['misses'] == 3
    assert replaced['evictions'] == 1


def test_miss_types_and_disk_read_savings_are_explained():
    cache = LRUCache(2)
    events = cache.run([1, 2, 1, 3, 2])
    assert [event['miss_type'] for event in events] == [
        'compulsory', 'compulsory', None, 'compulsory', 'capacity'
    ]
    summary = cache.summary()
    assert summary['hits'] == 1
    assert summary['misses'] == 4
    assert summary['disk_reads'] == 4
    assert summary['disk_reads_saved'] == 1
    assert summary['compulsory_misses'] == 3
    assert summary['capacity_misses'] == 1
    assert summary['total_requests'] == 5


def test_empty_run_summary_is_safe():
    cache = LRUCache(3)
    assert cache.run([]) == []
    summary = cache.summary()
    assert summary['total_requests'] == 0
    assert summary['hit_percent'] == 0
    assert summary['miss_percent'] == 0
    assert summary['unused_frames'] == 3


@pytest.mark.parametrize('capacity', [0, -1, True, 33, 1.5])
def test_invalid_capacity_is_rejected(capacity):
    with pytest.raises(ValueError):
        LRUCache(capacity)


def test_invalid_block_is_rejected():
    cache = LRUCache(2)
    with pytest.raises(ValueError):
        cache.access(-1)
    with pytest.raises(ValueError):
        cache.access(True)


def test_run_rejects_more_than_200_requests():
    cache = LRUCache(2)
    with pytest.raises(ValueError):
        cache.run(list(range(201)))
