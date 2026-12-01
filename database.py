# Ethan Kilpatrick - EUID: emk0142
# database.py

import json
import math
import os
import time
from copy import deepcopy
from pathlib import Path

from index import CustomIndex


class Database:
    def __init__(self, filename="data.db"):
        self.filename = Path(filename)
        self.index = CustomIndex()
        self.transaction_index = None
        self.pending_operations = []

        self.filename.touch(exist_ok=True)
        self.load_database()

    @property
    def active_index(self):
        """Return the transaction index when a transaction is active."""
        if self.transaction_index is not None:
            return self.transaction_index

        return self.index

    def append_log(self, operations):
        """Append a batch of operations and synchronize it to disk."""
        record = json.dumps(operations) + "\n"

        with self.filename.open("a", encoding="utf-8") as file:
            file.write(record)
            file.flush()
            os.fsync(file.fileno())

    def load_database(self):
        """Replay persistent operations when the program starts."""
        with self.filename.open("rb+") as file:
            while True:
                position = file.tell()
                line = file.readline()

                if not line:
                    break

                # Remove an incomplete final record after a crash.
                if not line.endswith(b"\n"):
                    file.seek(position)
                    file.truncate()
                    file.flush()
                    os.fsync(file.fileno())
                    break

                operations = json.loads(line)

                for operation in operations:
                    self.apply_operation(self.index, operation)

    def apply_operation(self, target, operation):
        """Apply a stored operation to an index."""
        command = operation[0]

        if command == "SET":
            _, key, value, kind, expires_at = operation
            target.set(key, value, kind, expires_at)

        elif command == "DEL":
            target.delete(operation[1])

        elif command == "FLUSHDB":
            target.clear()

        else:
            raise ValueError("Unknown log operation")

    def write_operations(self, operations):
        """Persist operations or stage them in a transaction."""
        operations = deepcopy(operations)

        if self.transaction_index is not None:
            self.pending_operations.extend(operations)

            for operation in operations:
                self.apply_operation(self.transaction_index, operation)
        else:
            self.append_log(operations)

            for operation in operations:
                self.apply_operation(self.index, operation)

    def store(self, key, value, kind="string", expires_at=None):
        """Store a value using the append-only log."""
        self.write_operations([["SET", key, value, kind, expires_at]])

    # --------------------------------------------------
    # Basic operations
    # --------------------------------------------------

    def set(self, key, value):
        self.store(key, value)
        return "OK"

    def get(self, key: str) -> str:
        """Retrieve a string value from the database."""
        entry = self.active_index.get(key)

        if entry is None:
            return ""

        if entry.kind != "string":
            return "ERROR: Wrong value type"

        return entry.value

    # --------------------------------------------------
    # Deletion and existence
    # --------------------------------------------------

    def delete(self, key):
        if not self.active_index.exists(key):
            return 0

        self.write_operations([["DEL", key]])
        return 1

    def exists(self, key):
        return int(self.active_index.exists(key))

    # --------------------------------------------------
    # Multiple operations
    # --------------------------------------------------

    def mset(self, arguments):
        if len(arguments) == 0 or len(arguments) % 2 != 0:
            return "ERROR: Invalid key-value pairs"

        operations = []

        for i in range(0, len(arguments), 2):
            key = arguments[i]
            value = arguments[i + 1]

            operations.append(["SET", key, value, "string", None])

        self.write_operations(operations)
        return "OK"

    def mget(self, keys):
        return [self.get(key) for key in keys]

    # --------------------------------------------------
    # Expiration
    # --------------------------------------------------

    def expire(self, key, seconds):
        entry = self.active_index.get(key)

        if entry is None:
            return 0

        if seconds <= 0:
            return self.delete(key)

        expires_at = time.time() + seconds

        self.store(key, entry.value, entry.kind, expires_at)

        return 1

    def ttl(self, key):
        entry = self.active_index.get(key)

        if entry is None:
            return -2

        if entry.expires_at is None:
            return -1

        remaining = entry.expires_at - time.time()

        if remaining <= 0:
            return -2

        return math.ceil(remaining)

    # --------------------------------------------------
    # Range queries
    # --------------------------------------------------

    def range_query(self, start, end):
        return self.active_index.range_keys(start, end)

    # --------------------------------------------------
    # Transactions
    # --------------------------------------------------

    def begin(self):
        if self.transaction_index is not None:
            return "ERROR: Transaction already active"

        self.transaction_index = self.index.clone()
        self.pending_operations = []

        return "OK"

    def commit(self):
        if self.transaction_index is None:
            return "ERROR: No active transaction"

        if self.pending_operations:
            self.append_log(self.pending_operations)

        self.index = self.transaction_index
        self.transaction_index = None
        self.pending_operations = []

        return "OK"

    def abort(self):
        if self.transaction_index is None:
            return "ERROR: No active transaction"

        self.transaction_index = None
        self.pending_operations = []

        return "OK"

    # --------------------------------------------------
    # Hash operations
    # Hash fields are stored in arrays, not dictionaries.
    # --------------------------------------------------

    def hset(self, hash_name, key, value):
        entry = self.active_index.get(hash_name)

        if entry is None:
            fields = []
            expires_at = None
        else:
            if entry.kind != "hash":
                return "ERROR: Wrong value type"

            fields = deepcopy(entry.value)
            expires_at = entry.expires_at

        for field in fields:
            if field[0] == key:
                field[1] = value

                self.store(hash_name, fields, "hash", expires_at)
                return 0

        fields.append([key, value])

        self.store(hash_name, fields, "hash", expires_at)

        return 1

    def hget(self, hash_name, key):
        entry = self.active_index.get(hash_name)

        if entry is None:
            return "(nil)"

        if entry.kind != "hash":
            return "ERROR: Wrong value type"

        for field in entry.value:
            if field[0] == key:
                return field[1]

        return "(nil)"

    def hgetall(self, hash_name):
        entry = self.active_index.get(hash_name)

        if entry is None:
            return []

        if entry.kind != "hash":
            return "ERROR: Wrong value type"

        result = []

        for key, value in entry.value:
            result.append(key)
            result.append(value)

        return result

    # --------------------------------------------------
    # List operations
    # --------------------------------------------------

    def push(self, key, value, left=False):
        entry = self.active_index.get(key)

        if entry is None:
            values = []
            expires_at = None
        else:
            if entry.kind != "list":
                return "ERROR: Wrong value type"

            values = deepcopy(entry.value)
            expires_at = entry.expires_at

        if left:
            values.insert(0, value)
        else:
            values.append(value)

        self.store(key, values, "list", expires_at)

        return len(values)

    def lpush(self, key, value):
        return self.push(key, value, left=True)

    def rpush(self, key, value):
        return self.push(key, value, left=False)
    
    def pop(self, key: str, left: bool = True) -> str:
        """Remove and return an element from either end of a list."""
        entry = self.active_index.get(key)

        if entry is None:
            return ""

        if entry.kind != "list":
            return "ERROR: Wrong value type"

        values = deepcopy(entry.value)

        if not values:
            return ""

        # Remove the first or last element.
        if left:
            value = values.pop(0)
        else:
            value = values.pop()

        # Delete the key when the list becomes empty.
        if not values:
            self.write_operations([["DEL", key]])
        else:
            self.store(
                key,
                values,
                "list",
                entry.expires_at
            )

        return value

    def lpop(self, key: str) -> str:
        """Remove and return the first element of a list."""
        return self.pop(key, left=True)

    def rpop(self, key: str) -> str:
        """Remove and return the last element of a list."""
        return self.pop(key, left=False)

    def lrange(self, key, start, stop):
        entry = self.active_index.get(key)

        if entry is None:
            return []

        if entry.kind != "list":
            return "ERROR: Wrong value type"

        values = entry.value
        length = len(values)

        if start < 0:
            start = length + start

        if stop < 0:
            stop = length + stop

        start = max(0, start)
        stop = min(length - 1, stop)

        if start >= length or stop < start:
            return []

        # The stop position is inclusive.
        return values[start : stop + 1]

    # --------------------------------------------------
    # Counter operations
    # --------------------------------------------------

    def change_counter(self, key, amount):
        entry = self.active_index.get(key)

        if entry is None:
            number = 0
            expires_at = None
        else:
            if entry.kind != "string":
                return "ERROR: Wrong value type"

            try:
                number = int(entry.value)
            except ValueError:
                return "ERROR: Value is not an integer"

            expires_at = entry.expires_at

        number += amount

        self.store(key, str(number), "string", expires_at)

        return number

    def incr(self, key):
        return self.change_counter(key, 1)

    def decr(self, key):
        return self.change_counter(key, -1)

    # --------------------------------------------------
    # Database management
    # --------------------------------------------------

    def flushdb(self):
        self.write_operations([["FLUSHDB"]])
        return "OK"
