import importlib.util
import pytest


@pytest.mark.skipif(importlib.util.find_spec('flask') is None, reason='Install requirements.txt to run Flask API tests.')
def test_cache_api_returns_explainable_trace_and_history():
    from app import app
    client = app.test_client()

    response = client.post('/api/cache/run', json={
        'capacity': 2,
        'requests': [1, 2, 1, 3]
    })
    assert response.status_code == 200
    payload = response.get_json()
    assert payload['success'] is True
    result = payload['result']
    assert result['summary']['hits'] == 1
    assert result['summary']['misses'] == 3
    assert result['summary']['disk_reads_saved'] == 1
    assert result['events'][2]['status'] == 'HIT'
    assert result['events'][2]['entries'] == [2, 1]
    assert result['events'][3]['evicted'] == 2
    assert result['events'][3]['miss_type'] == 'compulsory'
    assert result['run_id'] is not None

    history = client.get('/api/cache/history')
    assert history.status_code == 200
    history_payload = history.get_json()
    assert history_payload['success'] is True
    assert any(item['run_id'] == result['run_id'] for item in history_payload['history'])


def test_cache_api_rejects_invalid_requests():
    if importlib.util.find_spec('flask') is None:
        pytest.skip('Install requirements.txt to run Flask API tests.')
    from app import app
    client = app.test_client()
    assert client.post('/api/cache/run', json={'capacity': 2, 'requests': []}).status_code == 400
    assert client.post('/api/cache/run', json={'capacity': 2, 'requests': [1, -2]}).status_code == 400
    assert client.post('/api/cache/run', json={'capacity': 33, 'requests': [1]}).status_code == 400
