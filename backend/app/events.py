"""Event bus + distributed lock. Uses Redis when reachable, otherwise an in-process fallback."""
import json
import logging
import threading
import time
from collections import deque

from .config import settings

log = logging.getLogger("bos.events")
_KEY_LIST, _KEY_SEQ = "bos:events", "bos:event_seq"
_lock = threading.Lock()
_local_events: deque = deque(maxlen=200)
_local_seq = 0
_local_locks: dict[str, float] = {}
_redis = None
_redis_checked = False


def get_redis():
    """Return a connected Redis client or None (checked once)."""
    global _redis, _redis_checked
    if _redis_checked:
        return _redis
    _redis_checked = True
    try:
        import redis

        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, decode_responses=True)
        client.ping()
        _redis = client
        log.info("Redis connected at %s", settings.redis_url)
    except Exception as exc:  # noqa: BLE001
        log.warning("Redis unavailable (%s) - using in-process event bus", exc)
    return _redis


def backend_name() -> str:
    return "redis" if get_redis() else "memory"


def publish(event_type: str, data: dict | None = None) -> dict:
    global _local_seq
    r = get_redis()
    payload = {"type": event_type, "data": data or {}, "ts": time.time()}
    if r:
        try:
            payload["id"] = int(r.incr(_KEY_SEQ))
            pipe = r.pipeline()
            pipe.lpush(_KEY_LIST, json.dumps(payload))
            pipe.ltrim(_KEY_LIST, 0, 199)
            pipe.execute()
            return payload
        except Exception as exc:  # noqa: BLE001
            log.warning("Redis publish failed: %s", exc)
    with _lock:
        _local_seq += 1
        payload["id"] = _local_seq
        _local_events.appendleft(payload)
    return payload


def events_since(since: int = 0, limit: int = 100) -> list[dict]:
    r = get_redis()
    items: list[dict] = []
    if r:
        try:
            items = [json.loads(x) for x in r.lrange(_KEY_LIST, 0, 199)]
        except Exception:  # noqa: BLE001
            items = []
    else:
        with _lock:
            items = list(_local_events)
    items = [e for e in items if e["id"] > since]
    return sorted(items, key=lambda e: e["id"])[-limit:]


def acquire_lock(key: str, ttl: int = 300) -> bool:
    """Prevent duplicate workflow runs across API replicas."""
    r = get_redis()
    if r:
        try:
            return bool(r.set(f"bos:lock:{key}", "1", nx=True, ex=ttl))
        except Exception:  # noqa: BLE001
            pass
    with _lock:
        now = time.time()
        if _local_locks.get(key, 0) > now:
            return False
        _local_locks[key] = now + ttl
        return True


def release_lock(key: str) -> None:
    r = get_redis()
    if r:
        try:
            r.delete(f"bos:lock:{key}")
        except Exception:  # noqa: BLE001
            pass
    with _lock:
        _local_locks.pop(key, None)
