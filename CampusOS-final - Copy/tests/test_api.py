import importlib.util
import pytest


def test_read_only_api_endpoints():
    if importlib.util.find_spec("flask") is None:
        pytest.skip("Flask is installed from requirements.txt when running the application tests.")
    from app import app
    client = app.test_client()
    assert client.get('/api/health').status_code == 200
    dashboard = client.get('/api/dashboard/summary')
    assert dashboard.status_code == 200
    assert dashboard.get_json()['success'] is True
    assert 'students' in dashboard.get_json()['stats']
    assert client.get('/').status_code == 200
    assert client.get('/api/filesystem/fragmentation').status_code == 200
    assert client.get('/api/analytics/summary').status_code == 200
    assert client.get('/api/simulations/history').status_code == 200
    assert client.get('/submissions').status_code == 404
    assert client.get('/workload').status_code == 404
    assert client.post('/api/workload/generate', json={}).status_code == 404
