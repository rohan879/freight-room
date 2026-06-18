import os
import sys

# Ensure backend directory is in sys.path to allow imports from other directories (e.g. agents)
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.append(backend_dir)

import redis.asyncio as redis  # noqa: E402
from config import settings  # noqa: E402


def get_redis_client():
    return redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        ssl_cert_reqs=None,
        health_check_interval=30,
        socket_connect_timeout=15.0,
        socket_timeout=15.0
    )

