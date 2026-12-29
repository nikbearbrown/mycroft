import requests

API_BASE = "http://localhost:8000"
EDGE_BASE = "http://localhost:3000"


def test_health_readiness_probe():
    resp = requests.get(f"{API_BASE}/health", timeout=5)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["checks"]["redis"] == "ok"
    assert body["checks"]["sqlite"] == "ok"


def test_prometheus_metrics_exposed():
    resp = requests.get(f"{API_BASE}/metrics", timeout=5)
    assert resp.status_code == 200
    assert "python_gc_objects_collected_total" in resp.text


def test_nginx_proxy_and_security_headers():
    resp = requests.get(f"{EDGE_BASE}/api/health", timeout=5)
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"


def test_nginx_edge_rate_limiting():
    # Burst past Nginx's 10r/s + burst=20 limit to confirm 429 enforcement
    statuses = [
        requests.get(f"{EDGE_BASE}/api/health", timeout=5).status_code
        for _ in range(35)
    ]
    assert 200 in statuses
    assert 429 in statuses, f"Expected 429 rate limit response, got: {set(statuses)}"