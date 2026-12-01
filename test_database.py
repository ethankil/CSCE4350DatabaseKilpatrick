# Ethan Kilpatrick - EUID: emk0142
# test_database.py

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database import Database


class TestDatabase(unittest.TestCase):
    """Validate database operations and persistent storage."""

    def setUp(self) -> None:
        """Create an isolated temporary database for each test."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.filename = Path(self.temp_dir.name) / "data.db"
        self.db = Database(self.filename)

    def tearDown(self) -> None:
        """Remove temporary files after each test."""
        self.temp_dir.cleanup()

    def run_cli(self, commands: str) -> list[str]:
        """Execute commands through the database CLI."""
        script = Path(__file__).resolve().parent / "main.py"

        result = subprocess.run(
            [sys.executable, str(script)],
            input=commands,
            capture_output=True,
            text=True,
            cwd=self.temp_dir.name,
            check=True,
            timeout=10
        )

        return result.stdout.splitlines()

    # --------------------------------------------------
    # Basic operations
    # --------------------------------------------------

    def test_set_and_get(self) -> None:
        """Verify that a stored value can be retrieved."""
        self.assertEqual(
            self.db.set("name", "Ethan"), "OK"
        )
        self.assertEqual(
            self.db.get("name"), "Ethan"
        )

    def test_missing_key(self) -> None:
        """Verify that a nonexistent key returns an empty value."""
        self.assertEqual(self.db.get("missing"), "")

    def test_last_write_wins(self) -> None:
        """Verify that the latest write replaces an older value."""
        self.db.set("name", "John")
        self.db.set("name", "David")

        self.assertEqual(
            self.db.get("name"), "David"
        )

    # --------------------------------------------------
    # Deletion and existence
    # --------------------------------------------------

    def test_delete(self) -> None:
        """Verify deletion of existing and nonexistent keys."""
        self.db.set("name", "Ethan")

        self.assertEqual(self.db.delete("name"), 1)
        self.assertEqual(self.db.get("name"), "")
        self.assertEqual(self.db.delete("name"), 0)

    def test_exists(self) -> None:
        """Verify key existence detection."""
        self.db.set("name", "Ethan")

        self.assertEqual(self.db.exists("name"), 1)
        self.assertEqual(self.db.exists("missing"), 0)

    # --------------------------------------------------
    # Multiple operations
    # --------------------------------------------------

    def test_mset(self) -> None:
        """Verify that multiple key-value pairs can be stored."""
        result = self.db.mset([
            "name", "Ethan",
            "age", "27"
        ])

        self.assertEqual(result, "OK")
        self.assertEqual(self.db.get("name"), "Ethan")
        self.assertEqual(self.db.get("age"), "27")

    def test_mget(self) -> None:
        """Verify retrieval of multiple keys in order."""
        self.db.set("a", "one")
        self.db.set("b", "two")

        self.assertEqual(
            self.db.mget(["a", "b", "c"]),
            ["one", "two", ""]
        )

    def test_invalid_mset(self) -> None:
        """Verify rejection of incomplete key-value pairs."""
        result = self.db.mset(["a", "one", "b"])

        self.assertEqual(
            result,
            "ERROR: Invalid key-value pairs"
        )

        self.assertEqual(self.db.exists("a"), 0)

    # --------------------------------------------------
    # Expiration
    # --------------------------------------------------

    def test_expiration(self) -> None:
        """Verify that expired keys cannot be retrieved."""
        with patch("time.time", return_value=1000):
            self.db.set("temporary", "value")

            self.assertEqual(
                self.db.expire("temporary", 5), 1
            )

        with patch("time.time", return_value=1006):
            self.assertEqual(
                self.db.get("temporary"), ""
            )

    def test_ttl(self) -> None:
        """Verify remaining time-to-live values."""
        with patch("time.time", return_value=1000):
            self.db.set("permanent", "value")
            self.db.set("temporary", "value")
            self.db.expire("temporary", 10)

            self.assertEqual(
                self.db.ttl("permanent"), -1
            )

            self.assertEqual(
                self.db.ttl("temporary"), 10
            )

            self.assertEqual(
                self.db.ttl("missing"), -2
            )

    def test_expiration_persistence(self) -> None:
        """Verify expiration remains effective after restarting."""
        with patch("time.time", return_value=1000):
            self.db.set("temporary", "value")
            self.db.expire("temporary", 5)

        with patch("time.time", return_value=1006):
            restarted = Database(self.filename)

            self.assertEqual(
                restarted.get("temporary"), ""
            )

    # --------------------------------------------------
    # Range queries
    # --------------------------------------------------

    def test_range(self) -> None:
        """Verify inclusive lexicographical range queries."""
        self.db.set("apple", "1")
        self.db.set("banana", "2")
        self.db.set("cherry", "3")
        self.db.set("orange", "4")

        self.assertEqual(
            self.db.range_query("apple", "cherry"),
            ["apple", "banana", "cherry"]
        )

    def test_range_open_end(self) -> None:
        """Verify range queries without an upper boundary."""
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.db.set("c", "3")

        self.assertEqual(
            self.db.range_query("b", ""),
            ["b", "c"]
        )

    def test_range_open_start(self) -> None:
        """Verify range queries without a lower boundary."""
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.db.set("c", "3")

        self.assertEqual(
            self.db.range_query("", "b"),
            ["a", "b"]
        )

    def test_range_unrestricted(self) -> None:
        """Verify range queries without either boundary."""
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.db.set("c", "3")

        self.assertEqual(
            self.db.range_query("", ""),
            ["a", "b", "c"]
        )

    # --------------------------------------------------
    # Transactions
    # --------------------------------------------------

    def test_transaction_commit(self) -> None:
        """Verify committed changes persist after restarting."""
        self.assertEqual(self.db.begin(), "OK")

        self.db.set("name", "Ethan")

        self.assertEqual(
            self.db.get("name"), "Ethan"
        )

        self.assertEqual(self.db.commit(), "OK")

        restarted = Database(self.filename)

        self.assertEqual(
            restarted.get("name"), "Ethan"
        )

    def test_transaction_abort(self) -> None:
        """Verify that aborted changes are discarded."""
        self.db.set("name", "Original")

        self.db.begin()
        self.db.set("name", "Changed")
        self.db.set("temporary", "value")

        self.assertEqual(self.db.abort(), "OK")

        self.assertEqual(
            self.db.get("name"), "Original"
        )

        self.assertEqual(
            self.db.get("temporary"), ""
        )

    def test_uncommitted_transaction(self) -> None:
        """Verify uncommitted changes are not written to disk."""
        self.db.begin()
        self.db.set("uncommitted", "value")

        restarted = Database(self.filename)

        self.assertEqual(
            restarted.get("uncommitted"), ""
        )

    # --------------------------------------------------
    # Hash operations
    # --------------------------------------------------

    def test_hset_and_hget(self) -> None:
        """Verify insertion, retrieval, and updating of hash fields."""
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

    def test_hgetall(self) -> None:
        """Verify retrieval of every field in a hash."""
        self.db.hset("user", "name", "Ethan")
        self.db.hset("user", "age", "27")

        self.assertEqual(
            self.db.hgetall("user"),
            ["name", "Ethan", "age", "27"]
        )

    # --------------------------------------------------
    # List operations
    # --------------------------------------------------

    def test_lpush(self) -> None:
        """Verify insertion at the beginning of a list."""
        self.assertEqual(
            self.db.lpush("items", "one"), 1
        )

        self.assertEqual(
            self.db.lpush("items", "two"), 2
        )

        self.assertEqual(
            self.db.lrange("items", 0, -1),
            ["two", "one"]
        )

    def test_rpush(self) -> None:
        """Verify insertion at the end of a list."""
        self.db.rpush("items", "one")
        self.db.rpush("items", "two")

        self.assertEqual(
            self.db.lrange("items", 0, -1),
            ["one", "two"]
        )

    def test_lrange(self) -> None:
        """Verify inclusive list ranges and negative indexes."""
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

    def test_lpop(self) -> None:
        """Verify removal from the beginning of a list."""
        self.db.rpush("items", "one")
        self.db.rpush("items", "two")
        self.db.lpush("items", "three")

        self.assertEqual(
            self.db.lpop("items"), "three"
        )

        self.assertEqual(
            self.db.lrange("items", 0, -1),
            ["one", "two"]
        )

    def test_rpop(self) -> None:
        """Verify removal from the end of a list."""
        self.db.rpush("items", "one")
        self.db.rpush("items", "two")

        self.assertEqual(
            self.db.rpop("items"), "two"
        )

        self.assertEqual(
            self.db.rpop("items"), "one"
        )

        self.assertEqual(
            self.db.rpop("items"), ""
        )

    def test_pop_persistence(self) -> None:
        """Verify removed list elements remain removed."""
        self.db.rpush("items", "one")
        self.db.rpush("items", "two")
        self.db.lpop("items")

        restarted = Database(self.filename)

        self.assertEqual(
            restarted.lrange("items", 0, -1),
            ["two"]
        )

    def test_list_transaction_abort(self) -> None:
        """Verify list modifications can be rolled back."""
        self.db.rpush("items", "one")
        self.db.rpush("items", "two")

        self.db.begin()
        self.db.lpop("items")
        self.db.rpush("items", "three")
        self.db.abort()

        self.assertEqual(
            self.db.lrange("items", 0, -1),
            ["one", "two"]
        )

    # --------------------------------------------------
    # Counter operations
    # --------------------------------------------------

    def test_incr(self) -> None:
        """Verify incrementing an integer value."""
        self.assertEqual(self.db.incr("counter"), 1)
        self.assertEqual(self.db.incr("counter"), 2)
        self.assertEqual(self.db.get("counter"), "2")

    def test_decr(self) -> None:
        """Verify decrementing an integer value."""
        self.db.set("counter", "10")

        self.assertEqual(self.db.decr("counter"), 9)
        self.assertEqual(self.db.decr("counter"), 8)

    # --------------------------------------------------
    # Database management
    # --------------------------------------------------

    def test_flushdb(self) -> None:
        """Verify that all keys are removed persistently."""
        self.db.set("a", "one")
        self.db.set("b", "two")

        self.assertEqual(self.db.flushdb(), "OK")
        self.assertEqual(self.db.exists("a"), 0)
        self.assertEqual(self.db.exists("b"), 0)

        restarted = Database(self.filename)

        self.assertEqual(restarted.exists("a"), 0)
        self.assertEqual(restarted.exists("b"), 0)

    # --------------------------------------------------
    # Persistence
    # --------------------------------------------------

    def test_persistence(self) -> None:
        """Verify that different data types survive restarting."""
        self.db.set("name", "Ethan")
        self.db.set("deleted", "value")
        self.db.delete("deleted")
        self.db.hset("user", "age", "27")
        self.db.rpush("items", "one")
        self.db.incr("counter")

        restarted = Database(self.filename)

        self.assertEqual(
            restarted.get("name"), "Ethan"
        )

        self.assertEqual(
            restarted.get("deleted"), ""
        )

        self.assertEqual(
            restarted.hget("user", "age"), "27"
        )

        self.assertEqual(
            restarted.lrange("items", 0, -1),
            ["one"]
        )

        self.assertEqual(
            restarted.get("counter"), "1"
        )

    # --------------------------------------------------
    # Command-line and black-box compatibility
    # --------------------------------------------------

    def test_command_line_interface(self) -> None:
        """Verify basic commands through standard input."""
        output = self.run_cli(
            "SET name Ethan\n"
            "GET name\n"
            "EXISTS name\n"
            "EXIT\n"
        )

        self.assertEqual(
            output,
            ["OK", "Ethan", "1"]
        )

    def test_cli_missing_key(self) -> None:
        """Verify an empty response for a nonexistent key."""
        output = self.run_cli(
            "GET missing\n"
            "EXIT\n"
        )

        self.assertEqual(output, [""])

    def test_cli_mget(self) -> None:
        """Verify MGET returns one value per output line."""
        output = self.run_cli(
            "MSET a one b two c three\n"
            "MGET a b c\n"
            "EXIT\n"
        )

        self.assertEqual(
            output,
            ["OK", "one", "two", "three"]
        )

    def test_cli_range(self) -> None:
        """Verify open range boundaries and END markers."""
        output = self.run_cli(
            "MSET a 1 b 2 c 3 d 4 e 5\n"
            "RANGE b d\n"
            'RANGE d ""\n'
            'RANGE "" b\n'
            'RANGE "" ""\n'
            "EXIT\n"
        )

        self.assertEqual(
            output,
            [
                "OK",
                "b", "c", "d", "END",
                "d", "e", "END",
                "a", "b", "END",
                "a", "b", "c", "d", "e", "END"
            ]
        )

    def test_cli_list_commands(self) -> None:
        """Verify list output formatting and pop operations."""
        output = self.run_cli(
            "RPUSH items item1\n"
            "RPUSH items item2\n"
            "LPUSH items item3\n"
            "LRANGE items 0 -1\n"
            "LPOP items\n"
            "RPOP items\n"
            "LRANGE items 0 -1\n"
            "EXIT\n"
        )

        self.assertEqual(
            output,
            [
                "1",
                "2",
                "3",
                "item3",
                "item1",
                "item2",
                "END",
                "item3",
                "item2",
                "item1",
                "END"
            ]
        )


if __name__ == "__main__":
    unittest.main()
