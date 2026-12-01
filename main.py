# Ethan Kilpatrick - EUID: emk0142
# main.py

import shlex
import sys

from database import Database


def execute_command(db, command, args):
    """Execute a command and return its result."""

    # Basic operations
    if command == "SET" and len(args) >= 2:
        return db.set(args[0], " ".join(args[1:]))

    elif command == "GET" and len(args) == 1:
        return db.get(args[0])

    # Deletion and existence
    elif command == "DEL" and len(args) == 1:
        return db.delete(args[0])

    elif command == "EXISTS" and len(args) == 1:
        return db.exists(args[0])

    # Multiple operations
    elif command == "MSET" and len(args) >= 2:
        return db.mset(args)

    elif command == "MGET" and len(args) >= 1:
        return db.mget(args)

    # Expiration
    elif command == "EXPIRE" and len(args) == 2:
        return db.expire(args[0], int(args[1]))

    elif command == "TTL" and len(args) == 1:
        return db.ttl(args[0])

    # Range queries
    elif command == "RANGE" and len(args) == 2:
        return db.range_query(args[0], args[1])

    # Transactions
    elif command == "BEGIN" and len(args) == 0:
        return db.begin()

    elif command == "COMMIT" and len(args) == 0:
        return db.commit()

    elif command == "ABORT" and len(args) == 0:
        return db.abort()

    # Hash operations
    elif command == "HSET" and len(args) >= 3:
        return db.hset(args[0], args[1], " ".join(args[2:]))

    elif command == "HGET" and len(args) == 2:
        return db.hget(args[0], args[1])

    elif command == "HGETALL" and len(args) == 1:
        return db.hgetall(args[0])

    # List operations
    elif command == "LPUSH" and len(args) >= 2:
        return db.lpush(args[0], " ".join(args[1:]))

    elif command == "RPUSH" and len(args) >= 2:
        return db.rpush(args[0], " ".join(args[1:]))

    elif command == "LRANGE" and len(args) == 3:
        return db.lrange(args[0], int(args[1]), int(args[2]))

    # Counter operations
    elif command == "INCR" and len(args) == 1:
        return db.incr(args[0])

    elif command == "DECR" and len(args) == 1:
        return db.decr(args[0])

    # Database management
    elif command == "FLUSHDB" and len(args) == 0:
        return db.flushdb()

    return "ERROR: Invalid command or arguments"


def format_output(result, command: str = "") -> str:
    """Format database responses for black-box testing."""
    if isinstance(result, list):
        values = [str(value) for value in result]

        if command == "MGET":
            return "\n".join(values)

        if command in ("RANGE", "LRANGE"):
            return "\n".join(values + ["END"])

        if not values:
            return "(empty)"

        return " ".join(values)

    return str(result)


def main():
    db = Database("data.db")

    # Read from STDIN for interactive and automated testing.
    for line in sys.stdin:
        line = line.strip()

        if not line:
            continue

        try:
            parts = shlex.split(line)

            if not parts:
                continue

            command = parts[0].upper()
            args = parts[1:]

            # Gracefully close the program.
            if command == "EXIT" and not args:
                break

            result = execute_command(db, command, args)

            if result is not None:
                print(format_output(result, command), flush=True)

        except ValueError:
            print("ERROR: Invalid argument", flush=True)

        except OSError:
            print("ERROR: Storage operation failed", flush=True)

    # Discard any uncommitted transaction before exiting.
    if db.transaction_index is not None:
        db.abort()


if __name__ == "__main__":
    main()
