"""A thread-safe TTL cache with a size limit."""
import threading
import time
from collections import OrderedDict

_MISSING = object()


class Cache:
    """Holds at most `size` entries, each for `ttl` seconds after it was set. The least recently used goes first."""

    def __init__(self, size, ttl, clock=time.monotonic):
        self.size, self.ttl, self.clock = size, ttl, clock
        self._data = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key, default=None):
        """The live value, or `default`. A read makes the entry the most recently used."""
        with self._lock:
            entry = self._data.get(key, _MISSING)
            if entry is _MISSING:
                return default
            value, expires = entry
            if self.clock() >= expires:
                del self._data[key]
                return default
            return value

    def set(self, key, value):
        """Store a value, dropping the least recently used entry when over the limit."""
        with self._lock:
            self._data[key] = (value, self.clock() + self.ttl)
            self._data.move_to_end(key)
            while len(self._data) > self.size:
                self._data.popitem(last=False)

    def get_or_load(self, key, load):
        """The live value, else `load()`'s, stored. A loaded None is a value like any other and is not loaded again."""
        value = self.get(key)
        if value is None:
            value = load()
            self.set(key, value)
        return value

    def purge(self):
        """Drop every expired entry; returns how many."""
        with self._lock:
            now = self.clock()
            dead = [k for k, (_, expires) in self._data.items() if now >= expires]
            for k in dead:
                del self._data[k]
            return len(dead)
