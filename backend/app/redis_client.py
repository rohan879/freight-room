import redis.asyncio as redis
from .config import settings

def get_redis_client():
    return redis.from_url(settings.REDIS_URL, decode_responses=True)
