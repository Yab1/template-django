from core.common.utils import invalidate_list_cache


def test_invalidate_list_cache_is_callable_noop():
    invalidate_list_cache("cookbook:recipe:list")
