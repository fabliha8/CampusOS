import pytest
from modules.scheduling import run_scheduling
@pytest.mark.parametrize('alg',['fcfs','sstf','scan','c_scan','look'])
def test_algorithms_return_path(alg):
    r=run_scheduling(alg,[10,20,30],15,100,'right'); assert r['sequence'][0]==15 and r['total_head_movement']>=0
def test_invalid_request():
    with pytest.raises(ValueError): run_scheduling('fcfs',[100],0,100)

def test_empty_queue_has_no_movement():
    for alg in ['fcfs','sstf','scan','c_scan','look']:
        r=run_scheduling(alg,[],15,100,'right')
        assert r['sequence']==[15] and r['total_head_movement']==0
