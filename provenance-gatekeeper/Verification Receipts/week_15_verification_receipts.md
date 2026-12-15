# Week 15 Verification Receipts — Full-Stack Docker & Nginx Reverse Proxy

**Work Window:** 07 Dec – 13 Dec 2026  
**Verification Date:** 2026-12-15  
**Scope:** Multi-stage React + Vite Dockerfile (`node:22-alpine` → `nginx:1.27-alpine`), Nginx reverse proxy (`/api/` → `gatekeeper:8000`), and 5-service `docker-compose.yml` orchestration.

## Linked Deliverables
- **Work Video (16:9 & 9:16):** https://drive.google.com/drive/folders/1Gxwb_WJAMQCoGI9tM87IuHnCEb-J0vt6
- **STEM AI Video (16:9 & 9:16):** https://drive.google.com/drive/folders/1-l7WtN8Y3whxgUYlAVgvfp9FflZSxqie

---

## 1. Full-Stack Container Health (`docker ps`)

All five microservices (`gatekeeper-dashboard`, `provenance-gatekeeper`, `prometheus-telemetry`, `redis-cache`, and `n8n-automation`) launched via `docker compose up -d --build`:

```text
NAMES                   STATUS                    PORTS
gatekeeper-dashboard    Up 45 seconds             0.0.0.0:3000->80/tcp, [::]:3000->80/tcp
provenance-gatekeeper   Up 45 seconds (healthy)   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
prometheus-telemetry    Up 42 minutes             0.0.0.0:9090->9090/tcp, [::]:9090->9090/tcp
redis-cache             Up 42 minutes             0.0.0.0:6379->6379/tcp, [::]:6379->6379/tcp
n8n-automation          Up 42 minutes             0.0.0.0:5678->5678/tcp, [::]:5678->5678/tcp
```

---

## 2. Multi-Stage Dashboard Image Size (`docker images`)

Confirms that Stage 2 (`nginx:1.27-alpine`) stripped out Node.js and `node_modules`, producing a `21.1MB` content-size production image (`74MB` on disk):

```text
IMAGE                                    ID             DISK USAGE   CONTENT SIZE   EXTRA
provenance-gatekeeper-dashboard:latest   fb33b37f9130         74MB         21.1MB    U
```

---

## 3. Container Runtime Logs (`docker logs`)

### `gatekeeper-dashboard` (Nginx)
```text
2026/12/15 17:09:35 [notice] 1#1: getrlimit(RLIMIT_NOFILE): 1048576:1048576
2026/12/15 17:09:35 [notice] 1#1: start worker processes
2026/12/15 17:09:35 [notice] 1#1: start worker process 29
2026/12/15 17:09:35 [notice] 1#1: start worker process 30
2026/12/15 17:09:35 [notice] 1#1: start worker process 31
2026/12/15 17:09:35 [notice] 1#1: start worker process 32
2026/12/15 17:09:35 [notice] 1#1: start worker process 33
2026/12/15 17:09:35 [notice] 1#1: start worker process 34
2026/12/15 17:09:35 [notice] 1#1: start worker process 35
2026/12/15 17:09:35 [notice] 1#1: start worker process 36
```

### `provenance-gatekeeper` (FastAPI / Uvicorn)
```text
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     172.19.0.6:37388 - "GET /metrics HTTP/1.1" 404 Not Found
INFO:     127.0.0.1:56128 - "GET /docs HTTP/1.1" 200 OK
INFO:     172.19.0.6:37388 - "GET /metrics HTTP/1.1" 404 Not Found
INFO:     172.19.0.6:37388 - "GET /metrics HTTP/1.1" 404 Not Found
INFO:     172.19.0.6:37388 - "GET /metrics HTTP/1.1" 404 Not Found
INFO:     172.19.0.6:37388 - "GET /metrics HTTP/1.1" 404 Not Found
```

---

## 4. Verification Observations
- **Passed:** All 5 containers are running; `provenance-gatekeeper` healthcheck (`GET /docs 200 OK`) is healthy; `gatekeeper-dashboard` built as a lean `21.1MB` multi-stage Nginx image and started worker processes cleanly on port `3000`.
- **Observed Gap (Tracked):** Prometheus (`172.19.0.6`) is actively scraping `gatekeeper:8000/metrics`, which currently returns `404 Not Found`—confirming the Prometheus container networking is live while the `/metrics` instrumentator route needs to be re-verified in `app/main.py`.