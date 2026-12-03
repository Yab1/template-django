# pyright: reportArgumentType=false
"""
Django Channels layer (WebSocket fan-out).

``InMemoryChannelLayer`` only works inside a single process. ``make dev`` runs
Daphne (WS consumers) and Celery (``InAppAdapter`` → ``realtime_publish``) in
separate processes, so Redis is required for in-app notification pushes to reach
open sockets.

Use a dedicated Redis DB (default ``/2``) so channel keys stay separate from
``DJANGO_CACHE_REDIS_URL`` (typically ``/1``).

Mirror host/password from ``DJANGO_CACHE_REDIS_URL`` and change the DB index.
"""

from config.env import env

DJANGO_CHANNEL_REDIS_URL = env.str(
    "DJANGO_CHANNEL_REDIS_URL",
    default="redis://127.0.0.1:6379/2",
)

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [
                {
                    "address": DJANGO_CHANNEL_REDIS_URL,
                    # redis-py 8 default socket_timeout is 5s, same as
                    # RedisChannelLayer.brpop_timeout. Client then aborts
                    # BZPOPMIN before Redis returns nil → TimeoutError.
                    "socket_timeout": None,
                },
            ],
        },
    },
}
