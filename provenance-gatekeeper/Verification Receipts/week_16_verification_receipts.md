# Week 16 Verification Receipts — Production Hardening, Healthchecks & Telemetry Recovery

**Work Window:** 14 Dec – 20 Dec 2026

**Verification Date:** 2026-12-20

**Scope:** Restoring Prometheus `/metrics` (`200 OK`), adding dependency-aware `/health` readiness probe (Redis + SQLite), enforcing `condition: service_healthy` in `docker-compose.yml`, and adding Nginx rate limiting and HTTP security headers.

## Linked Deliverables

* **Work Video (16:9 & 9:16):** https://drive.google.com/drive/folders/17isvlzMhJAALzt4FLs_Mt_AThrgfoiJo

* **STEM AI Video (16:9 & 9:16):** https://drive.google.com/drive/folders/1qSkerAZP6ubT3iR4vpv4_lJTHJQQDmfG

## 1. Full-Stack Container Health (`docker ps`)

```text
NAMES                   STATUS                     PORTS
prometheus-telemetry    Up 4 minutes               0.0.0.0:9090->9090/tcp, [::]:9090->9090/tcp
gatekeeper-dashboard    Up 3 minutes (unhealthy)   0.0.0.0:3000->80/tcp, [::]:3000->80/tcp
provenance-gatekeeper   Up 4 minutes (healthy)     0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
redis-cache             Up 4 minutes (healthy)     0.0.0.0:6379->6379/tcp, [::]:6379->6379/tcp
n8n-automation          Up 4 minutes               0.0.0.0:5678->5678/tcp, [::]:5678->5678/tcp
```

## 2. Dependency-Aware Readiness Probe (`GET /health`)

Confirms FastAPI actively verifies live Redis and SQLite connectivity and returns `200 OK`:

```http
HTTP/1.1 200 OK
date: Mon, 21 Dec 2026 03:36:32 GMT
server: uvicorn
content-length: 69
content-type: application/json
vary: Origin

{"status":"healthy","checks":{"api":"ok","redis":"ok","sqlite":"ok"}}
```

## 3. Prometheus Telemetry Recovery (`GET /metrics`)

Confirms Week 15's `404 Not Found` regression is resolved and Prometheus metrics are exposed:

```http
HTTP/1.1 200 OK
date: Mon, 21 Dec 2026 03:36:32 GMT
server: uvicorn
content-length: 7466
content-type: text/plain; version=1.0.0; charset=utf-8
vary: Origin

# HELP python_gc_objects_collected_total Objects collected during gc
# TYPE python_gc_objects_collected_total counter
python_gc_objects_collected_total{generation="0"} 8703.0
python_gc_objects_collected_total{generation="1"} 1814.0
python_gc_objects_collected_total{generation="2"} 359.0
# HELP python_gc_objects_uncollectable_total Uncollectable objects found during GC
# TYPE python_gc_objects_uncollectable_total counter
python_gc_objects_uncollectable_total{generation="0"} 0.0
```

## 4. Nginx Edge Proxy & Security Headers (`HEAD /api/health`)

Confirms `nginx/1.27.5` injects all three security headers and proxies `/api/health` to FastAPI (`405 Method Not Allowed` with `allow: GET` is expected for `curl -I` / `HEAD` against a `GET`-only route):

```http
HTTP/1.1 405 Method Not Allowed
Server: nginx/1.27.5
Date: Mon, 21 Dec 2026 03:36:33 GMT
Content-Type: application/json
Content-Length: 31
Connection: keep-alive
allow: GET
vary: Origin
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
```

## 5. FastAPI Runtime Logs (`docker logs --tail 10 provenance-gatekeeper`)

Confirms Prometheus (`172.19.0.5`) is now scraping `/metrics` with `200 OK`, internal healthchecks pass, and Nginx (`172.19.0.6`) is proxying `/api/health` → `/health`:

```text
INFO:     172.19.0.5:60156 - "GET /metrics HTTP/1.1" 200 OK
INFO:     172.19.0.5:60156 - "GET /metrics HTTP/1.1" 200 OK
INFO:     127.0.0.1:49144 - "GET /health HTTP/1.1" 200 OK
INFO:     172.19.0.5:60156 - "GET /metrics HTTP/1.1" 200 OK
INFO:     172.19.0.5:60156 - "GET /metrics HTTP/1.1" 200 OK
INFO:     127.0.0.1:57872 - "GET /health HTTP/1.1" 200 OK
INFO:     172.19.0.5:60156 - "GET /metrics HTTP/1.1" 200 OK
INFO:     172.19.0.1:59564 - "GET /health HTTP/1.1" 200 OK
INFO:     172.19.0.1:59576 - "GET /metrics HTTP/1.1" 200 OK
INFO:     172.19.0.6:43936 - "HEAD /health HTTP/1.0" 405 Method Not Allowed
```

## 6. Verification Observations

* **Passed:** `redis-cache` and `provenance-gatekeeper` both report `(healthy)`. `/health` verifies live Redis and SQLite (`200 OK`), `/metrics` is restored (`200 OK` from Prometheus `172.19.0.5`), and Nginx `1.27.5` injects `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` headers while proxying `/api/` traffic.
* **Observed Gap (Tracked):** `gatekeeper-dashboard` serves traffic on port `3000` (confirmed by the Nginx `1.27.5` response) but reports `(unhealthy)` in `docker ps` because Alpine `wget` resolves `localhost` to IPv6 `[::1]` while Nginx listens on IPv4 `80`. Switching the healthcheck URL in `docker-compose.yml` from `http://localhost:80/` to `http://127.0.0.1:80/` resolves this probe mismatch.