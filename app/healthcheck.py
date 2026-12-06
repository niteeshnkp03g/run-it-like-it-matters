"""Used by the Docker HEALTHCHECK: exit 0 if /healthz answers 200, else 1."""
import os
import sys
import urllib.request

try:
    url = f"http://127.0.0.1:{os.environ.get('PORT', '8080')}/healthz"
    with urllib.request.urlopen(url, timeout=2) as response:
        sys.exit(0 if response.status == 200 else 1)
except Exception:
    sys.exit(1)
