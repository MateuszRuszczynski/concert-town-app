import hashlib

from django.conf import settings
from django.core.cache import cache

VERSION_KEY = "events:list:version"


def is_enabled():
    return settings.EVENT_LIST_CACHE_TTL > 0


def current_version():
    cache.add(VERSION_KEY, 1, None)
    return cache.get(VERSION_KEY, 1)


def bump_version():
    cache.add(VERSION_KEY, 1, None)
    cache.incr(VERSION_KEY)


def list_cache_key(request):
    digest = hashlib.sha256(request.build_absolute_uri().encode()).hexdigest()
    return f"events:list:v{current_version()}:{digest}"
