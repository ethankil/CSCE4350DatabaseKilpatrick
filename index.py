# Ethan Kilpatrick - EUID: emk0142
# index.py

import time
from copy import deepcopy
from dataclasses import dataclass


@dataclass
class Entry:
    key: str
    value: object
    kind: str = "string"
    expires_at: float | None = None


class CustomIndex:
    def __init__(self):
        self.entries = []

    def find(self, key):
        """Return the array position of a key."""
        for i, entry in enumerate(self.entries):
            if entry.key == key:
                return i
        return -1

    def get(self, key):
        """Retrieve an entry unless it has expired."""
        position = self.find(key)

        if position == -1:
            return None

        entry = self.entries[position]

        if entry.expires_at is not None:
            if time.time() >= entry.expires_at:
                self.entries.pop(position)
                return None

        return entry

    def set(self, key, value, kind="string", expires_at=None):
        """Insert a new entry or replace an existing entry."""
        position = self.find(key)
        entry = Entry(key, value, kind, expires_at)

        if position == -1:
            self.entries.append(entry)
        else:
            self.entries[position] = entry

    def delete(self, key):
        """Delete an existing key."""
        if self.get(key) is None:
            return False

        position = self.find(key)
        self.entries.pop(position)
        return True

    def exists(self, key):
        """Check whether a non-expired key exists."""
        return self.get(key) is not None

    def clear(self):
        """Remove every entry from the index."""
        self.entries.clear()

    def keys(self):
        """Return all non-expired keys."""
        result = []

        for entry in self.entries[:]:
            if self.get(entry.key) is not None:
                result.append(entry.key)

        return result

    
    def range_keys(self, start: str, end: str) -> list[str]:
        """Return sorted keys within inclusive lexical boundaries.

        Empty boundaries represent an unrestricted range.
        """
        return sorted(
            key
            for key in self.keys()
            if (start == "" or key >= start)
            and (end == "" or key <= end)
        )


    def clone(self):
        """Create an independent copy for transactions."""
        new_index = CustomIndex()
        new_index.entries = deepcopy(self.entries)
        return new_index
