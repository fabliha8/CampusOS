import pytest
from modules.allocation import allocate_blocks

def test_contiguous_first_fit():
    r=allocate_blocks([0,1,2,5,6],3,'contiguous'); assert r['blocks']==[0,1,2]
def test_contiguous_fragmented_fails():
    with pytest.raises(ValueError): allocate_blocks([0,2,4],2,'contiguous')
def test_linked_chain():
    r=allocate_blocks(list(range(20)),4,'linked'); assert len(r['blocks'])==4 and len(r['next_links'])==4
def test_indexed_has_index_and_data():
    r=allocate_blocks(list(range(20)),3,'indexed'); assert len(r['blocks'])==4 and len(r['index_entries'])==3
