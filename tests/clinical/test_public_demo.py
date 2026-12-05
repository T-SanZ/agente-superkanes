from fastapi.testclient import TestClient
from clinical import app as module

BODY = {'species': 'dog', 'context': 'Nombre de mascota: Nala', 'question': '¿Cómo se llama?', 'messages': []}

def setup_demo(monkeypatch):
    monkeypatch.setenv('CLINICAL_PUBLIC_DEMO_ENABLED', 'true')
    monkeypatch.setenv('CLINICAL_AUTH_MODE', 'superkanes')
    monkeypatch.setenv('SUPERKANES_API_URL', 'https://example.invalid/api/v1')
    module.demo_requests.clear()
    monkeypatch.setattr(module, 'get_service', lambda: object())
    monkeypatch.setattr(module, 'chat', lambda service, body: {'answer': 'Nala', 'sources': [], 'warning': 'Prueba'})
    return TestClient(module.app)

def test_public_demo_disabled_by_default(monkeypatch):
    monkeypatch.delenv('CLINICAL_PUBLIC_DEMO_ENABLED', raising=False)
    assert TestClient(module.app).post('/demo/chat', json=BODY).status_code == 404

def test_anonymous_demo_does_not_call_business_api(monkeypatch):
    client = setup_demo(monkeypatch)
    import clinical.auth
    def prohibited(*args, **kwargs):
        raise AssertionError('La demo no debe autorizarse contra la API de negocio')
    monkeypatch.setattr(clinical.auth, 'upstream', prohibited)
    response = client.post('/demo/chat', json=BODY)
    assert response.status_code == 200
    assert response.json()['answer'] == 'Nala'
    assert 'x-cost-usd' in response.headers
    assert client.post('/clinical/chat', json=BODY).status_code == 401
    assert client.get('/metrics').status_code == 401

def test_public_demo_rate_limit(monkeypatch):
    client = setup_demo(monkeypatch)
    for _ in range(20):
        assert client.post('/demo/chat', json=BODY).status_code == 200
    assert client.post('/demo/chat', json=BODY).status_code == 429

def test_public_demo_validates_input(monkeypatch):
    client = setup_demo(monkeypatch)
    assert client.post('/demo/chat', json={**BODY, 'context': 'x' * 40001}).status_code == 422

def test_concurrent_cold_start_initializes_once(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from functools import lru_cache
    import time
    calls = []
    @lru_cache
    def factory():
        calls.append(1)
        time.sleep(0.02)
        return object()
    monkeypatch.setattr(module, '_get_service_cached', factory)
    with ThreadPoolExecutor(max_workers=8) as executor:
        services = list(executor.map(lambda _: module.get_service(), range(8)))
    assert len(calls) == 1
    assert all(service is services[0] for service in services)
