#!/bin/sh
set -eu
export PYTHONPATH=".:/experiments"
uvicorn server:application --host 127.0.0.1 --port 8011 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
python - <<'PY'
import time
from urllib.request import urlopen
for attempt in range(30):
    try:
        with urlopen("http://127.0.0.1:8011/api/health/", timeout=4) as response:
            assert response.status == 200
        break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit("Experiment readiness timed out")
PY
python /experiments/client.py
