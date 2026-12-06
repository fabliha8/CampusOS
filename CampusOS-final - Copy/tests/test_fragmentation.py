import pytest
from modules.fragmentation import analyze_fragmentation


def make_blocks(free_numbers, total=12):
    return [
        {"block_number": number, "block_type": "free" if number in free_numbers else "data",
         "file_id": None if number in free_numbers else 1}
        for number in range(total)
    ]


def test_fragmentation_metrics_and_regions():
    result = analyze_fragmentation(make_blocks({0, 1, 4, 7, 8, 9}))
    assert result['free_blocks'] == 6
    assert result['largest_contiguous_free_region'] == 3
    assert result['free_region_count'] == 3
    assert result['external_fragmentation_percent'] == 50.0
    assert result['fragmented_free_blocks'] == 3


def test_contiguous_request_fails_due_to_external_fragmentation():
    result = analyze_fragmentation(make_blocks({0, 1, 4, 7, 8, 9}), requested_blocks=4)
    assert result['allocation_check']['outcome'] == 'blocked_by_external_fragmentation'
    assert result['allocation_check']['enough_total_free_space'] is True
    assert result['allocation_check']['largest_region_is_enough'] is False


def test_contiguous_request_fails_when_total_capacity_is_insufficient():
    result = analyze_fragmentation(make_blocks({0, 1, 4}), requested_blocks=4)
    assert result['allocation_check']['outcome'] == 'insufficient_total_space'


def test_contiguous_request_succeeds_in_one_large_region():
    result = analyze_fragmentation(make_blocks({6, 7, 8, 9, 10, 11}), requested_blocks=5)
    assert result['allocation_check']['outcome'] == 'success'


def test_requested_size_must_be_positive():
    with pytest.raises(ValueError):
        analyze_fragmentation(make_blocks({0, 1}), requested_blocks=0)
