# Week 17 Verification Receipts — CI/CD Pipeline, Automated Smoke Testing & Healthcheck Fix

**Work Window:** 21 Dec – 27 Dec 2026  
**Verification Date:** 2026-12-28  
**Scope:** Resolving the Week 16 `gatekeeper-dashboard` IPv6 healthcheck mismatch (`localhost` → `127.0.0.1`), adding a live black-box Pytest smoke suite (`tests/test_production_smoke.py`), and upgrading `.github/workflows/ci.yml` with `--wait` healthcheck gating and automated smoke testing.

## Linked Deliverables

* **Work Video (16:9 & 9:16):** https://drive.google.com/drive/folders/1jR5sUWhauTTFlV0dNoWHYycog9fEvUew
* **STEM AI Video (16:9 & 9:16):** https://drive.google.com/drive/folders/1z78t8Igbi01p58HaJNRPGd4QzL1TpdDN

---

## 1. Full-Stack Container Health (`docker ps`)

Confirms `gatekeeper-dashboard` now reports `(healthy)` alongside `provenance-gatekeeper` and `redis-cache` after switching the Alpine `wget` probe to `127.0.0.1`:

```text
NAMES                   STATUS                        PORTS
gatekeeper-dashboard    Up About a minute (healthy)   0.0.0.0:3000->80/tcp, [::]:3000->80/tcp
provenance-gatekeeper   Up About a minute (healthy)   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
prometheus-telemetry    Up 7 days                     0.0.0.0:9090->9090/tcp, [::]:9090->9090/tcp
redis-cache             Up 7 days (healthy)           0.0.0.0:6379->6379/tcp, [::]:6379->6379/tcp
n8n-automation          Up 7 days                     0.0.0.0:5678->5678/tcp, [::]:5678->5678/tcp
```

---

## 2. Automated Black-Box Production Smoke Suite (`pytest tests/test_production_smoke.py -v`)

Confirms all four live-container assertions pass against the running Docker stack (`/health` dependency checks, `/metrics` Prometheus exposure, Nginx reverse proxy + security headers, and `HTTP 429` edge rate-limiting):

```text
==================================================================== test session starts =====================================================================
platform win32 -- Python 3.13.1, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\onkar\AppData\Local\Programs\Python\Python313\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\onkar\mycroft\provenance-gatekeeper
plugins: anyio-4.15.1, langsmith-0.6.9
collected 4 items                                                                                                                                             

tests/test_production_smoke.py::test_health_readiness_probe PASSED                                                                                      [ 25%]
tests/test_production_smoke.py::test_prometheus_metrics_exposed PASSED                                                                                  [ 50%]
tests/test_production_smoke.py::test_nginx_proxy_and_security_headers PASSED                                                                            [ 75%]
tests/test_production_smoke.py::test_nginx_edge_rate_limiting PASSED                                                                                    [ 100%]

===================================================================== 4 passed in 0.70s ======================================================================
```

---

## 3. Verification Observations

* **Passed:** All three healthchecked services (`gatekeeper-dashboard`, `provenance-gatekeeper`, and `redis-cache`) report `(healthy)`, closing the Week 16 Alpine IPv6 probe gap.
* **Passed:** All 4 automated production smoke tests passed in `0.70s`, verifying live Redis/SQLite readiness, Prometheus `/metrics` exposure, Nginx security headers (`X-Content-Type-Options`, `X-Frame-Options`), and `429 Too Many Requests` burst throttling.
* **CI Integration:** `.github/workflows/ci.yml` has been updated to replace `sleep 12` with `docker compose up -d --build --wait` and run `tests/test_production_smoke.py` automatically on every push and Pull Request.