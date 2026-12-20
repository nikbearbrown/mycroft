# Reproducible runs: same Python, same libraries, on any machine.
#   docker build -t recon-triage .
#   docker run --rm recon-triage            # runs the tests
#   docker run --rm recon-triage bash -c "python scripts/tools/generate-seeded-data.py && scripts/run-sample.sh"
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["pytest", "-q"]
