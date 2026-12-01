# Ethan Kilpatrick - EUID: emk0142
# test_database.py
# Automated internal tests for the key-value database.

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database import Database


class TestDatabase(unittest.TestCase):

    def setUp(self):
        """Create a temporary database before each test."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.filename = Path(self.temp_dir.name) / "data.db"
        self.db = Database(self.filename)

    def tearDown(self):
        """Remove the temporary database after each test."""
        self.temp_dir.cleanup()

    def test_set_and_get(self):
        self.assertEqual(self.db.set("name", "Ethan"), "OK")
        self.assertEqual(self.db.get("name"), "Ethan")

    def test_missing_key(self):
        self.assertEqual(self.db.get("missing"), "(nil)")

    def test_last_write_wins(self):
        self.db.set("name", "John")
        self.db.set("name", "David")
        self.assertEqual(self.db.get("name"), "David")

    def test_delete(self):
        self.db.set("name", "Ethan")
        self.assertEqual(self.db.delete("name"), 1)
        self.assertEqual(self.db.get("name"), "(nil)")
        self.assertEqual(self.db.delete("name"), 0)

    def test_exists(self):
        self.db.set("name", "Ethan")
        self.assertEqual(self.db.exists("name"), 1)
        self.assertEqual(self.db.exists("missing"), 0)

    def test_mset(self):
        result = self.db.mset([
            "name", "Ethan",
            "age", "27"
        ])

        self.assertEqual(result, "OK")
        self.assertEqual(self.db.get("name"), "Ethan")
        self.assertEqual(self.db.get("age"), "27")

    def test_mget(self):
        self.db.set("a", "one")
        self.db.set("b", "two")

        self.assertEqual(
            self.db.mget(["a", "b", "c"]),
            ["one", "two", "(nil)"]
        )

    def test_invalid_mset(self):
        result = self.db.mset(["a", "one", "b"])
        self.assertEqual(
            result, "ERROR: Invalid key-value pairs"
        )
        self.assertEqual(self.db.exists("a"), 0)

    def test_expiration(self):
        with patch("time.time", return_value=1000):
            self.db.set("temporary", "value")
            self.assertEqual(
                self.db.expire("temporary", 5), 1
            )

        with patch("time.time", return_value=1006):
            self.assertEqual(
                self.db.get("temporary"), "(nil)"
            )

    def test_ttl(self):
        with patch("time.time", return_value=1000):
            self.db.set("permanent", "value")
            self.db.set("temporary", "value")
            self.db.expire("temporary", 10)

            self.assertEqual(self.db.ttl("permanent"), -1)
            self.assertEqual(self.db.ttl("temporary"), 10)
            self.assertEqual(self.db.ttl("missing"), -2)

    def test_range(self):
        self.db.set("apple", "1")
        self.db.set("banana", "2")
        self.db.set("cherry", "3")
        self.db.set("orange", "4")

        self.assertEqual(
            self.db.range_query("apple", "cherry"),
            ["apple", "banana", "cherry"]
        )

    def test_transaction_commit(self):
        self.assertEqual(self.db.begin(), "OK")
        self.db.set("name", "Ethan")
        self.assertEqual(self.db.get("name"), "Ethan")
        self.assertEqual(self.db.commit(), "OK")

        restarted = Database(self.filename)
        self.assertEqual(restarted.get("name"), "Ethan")

    def test_transaction_abort(self):
        self.db.set("name", "Original")
        self.db.begin()
        self.db.set("name", "Changed")
        self.db.set("temporary", "value")
        self.assertEqual(self.db.abort(), "OK")

        self.assertEqual(self.db.get("name"), "Original")
        self.assertEqual(self.db.get("temporary"), "(nil)")

    def test_uncommitted_transaction(self):
        self.db.begin()
        self.db.set("uncommitted", "value")

        restarted = Database(self.filename)

        self.assertEqual(
            restarted.get("uncommitted"), "(nil)"
        )

    def test_hset_and_hget(self):
        self.assertEqual(
            self.db.hset("user", "name", "Ethan"), 1
        )

        self.assertEqual(
            self.db.hget("user", "name"), "Ethan"
        )

        self.assertEqual(
            self.db.hset("user", "name", "John"), 0
        )

        self.assertEqual(
            self.db.hget("user", "name"), "John"
        )

    def test_hgetall(self):
        self.db.hset("user", "name", "Ethan")
        self.db.hset("user", "age", "27")

        self.assertEqual(
            self.db.hgetall("user"),
            ["name", "Ethan", "age", "27"]
        )

    def test_lpush(self):
        self.assertEqual(self.db.lpush("items", "one"), 1)
        self.assertEqual(self.db.lpush("items", "two"), 2)

        self.assertEqual(
            self.db.lrange("items", 0, -1),
            ["two", "one"]
        )

    def test_rpush(self):
        self.db.rpush("items", "one")
        self.db.rpush("items", "two")

        self.assertEqual(
            self.db.lrange("items", 0, -1),
            ["one", "two"]
        )

    def test_lrange(self):
        self.db.rpush("items", "one")
        self.db.rpush("items", "two")
        self.db.rpush("items", "three")

        self.assertEqual(
            self.db.lrange("items", 0, 1),
            ["one", "two"]
        )

        self.assertEqual(
            self.db.lrange("items", -2, -1),
            ["two", "three"]
        )

    def test_incr(self):
        self.assertEqual(self.db.incr("counter"), 1)
        self.assertEqual(self.db.incr("counter"), 2)
        self.assertEqual(self.db.get("counter"), "2")

    def test_decr(self):
        self.db.set("counter", "10")

        self.assertEqual(self.db.decr("counter"), 9)
        self.assertEqual(self.db.decr("counter"), 8)

    def test_flushdb(self):
        self.db.set("a", "one")
        self.db.set("b", "two")
        self.assertEqual(self.db.flushdb(), "OK")
        self.assertEqual(self.db.exists("a"), 0)
        self.assertEqual(self.db.exists("b"), 0)

        restarted = Database(self.filename)
        self.assertEqual(restarted.exists("a"), 0)

    def test_persistence(self):
        self.db.set("name", "Ethan")
        self.db.set("deleted", "value")
        self.db.delete("deleted")
        self.db.hset("user", "age", "27")
        self.db.rpush("items", "one")
        self.db.incr("counter")

        restarted = Database(self.filename)

        self.assertEqual(restarted.get("name"), "Ethan")
        self.assertEqual(restarted.get("deleted"), "(nil)")
        self.assertEqual(restarted.hget("user", "age"), "27")
        self.assertEqual(restarted.lrange("items", 0, -1), ["one"])
        self.assertEqual(restarted.get("counter"), "1")

    def test_expiration_persistence(self):
        with patch("time.time", return_value=1000):
            self.db.set("temporary", "value")
            self.db.expire("temporary", 5)

        with patch("time.time", return_value=1006):
            restarted = Database(self.filename)
            self.assertEqual(
                restarted.get("temporary"), "(nil)"
            )

    def test_command_line_interface(self):
        script = Path(__file__).resolve().parent / "main.py"

        result = subprocess.run(
            [sys.executable, str(script)],
            input="SET name Ethan\nGET name\nEXISTS name\nEXIT\n",
            capture_output=True,
            text=True,
            cwd=self.temp_dir.name,
            check=True
        )

        self.assertEqual(
            result.stdout.splitlines(),
            ["OK", "Ethan", "1"]
        )


if __name__ == "__main__":
    unittest.main()
