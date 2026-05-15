import threading

from utils.cache_utils import Cache


class TestCache:
    def test_set_and_get(self):
        cache = Cache()
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

    def test_get_missing_key(self):
        cache = Cache()
        assert cache.get("nonexistent") is None

    def test_has_key(self):
        cache = Cache()
        cache.set("key1", "value1")
        assert cache.has("key1") is True
        assert cache.has("nonexistent") is False

    def test_clear(self):
        cache = Cache()
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.clear()
        assert cache.has("key1") is False
        assert cache.has("key2") is False

    def test_len(self):
        cache = Cache()
        assert len(cache) == 0
        cache.set("key1", "value1")
        assert len(cache) == 1
        cache.set("key2", "value2")
        assert len(cache) == 2

    def test_overwrite(self):
        cache = Cache()
        cache.set("key1", "value1")
        cache.set("key1", "value2")
        assert cache.get("key1") == "value2"

    def test_thread_safety(self):
        cache = Cache()
        errors = []

        def worker():
            try:
                for i in range(100):
                    cache.set(f"key{i}", f"value{i}")
                    cache.get(f"key{i}")
                    cache.has(f"key{i}")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
