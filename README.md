# CSCE4350DatabaseKilpatrick
## Author

- Name: Ethan Kilpatrick
- EUID: emk0142

## Requirements

- Python 3.11 or newer
- Git
- Ruff for code linting

## Installation

Install the development dependencies:

```bash
python -m pip install -r requirements.txt
```

## Running the Database

From the project directory, execute:

```bash
python main.py
```

The program accepts commands through standard input
and returns results through standard output.

The data.db file is automatically created when the
program is launched.

## Supported Commands

| Command | Description |
|---|---|
| SET key value | Stores a key-value pair |
| GET key | Retrieves a value |
| EXIT | Gracefully closes the database |
| DEL key | Deletes a key |
| EXISTS key | Checks whether a key exists |
| MSET k1 v1 k2 v2 | Stores multiple key-value pairs |
| MGET k1 k2 | Retrieves multiple values |
| EXPIRE key seconds | Assigns an expiration time |
| TTL key | Returns the remaining time-to-live |
| RANGE start end | Retrieves keys in a lexical range |
| BEGIN | Starts a transaction |
| COMMIT | Saves a transaction |
| ABORT | Rolls back a transaction |
| HSET hash key value | Stores a hash field |
| HGET hash key | Retrieves a hash field |
| HGETALL hash | Retrieves all hash fields |
| LPUSH key value | Prepends a list element |
| RPUSH key value | Appends a list element |
| LRANGE key start stop | Retrieves a range of list elements |
| INCR key | Increments an integer value |
| DECR key | Decrements an integer value |
| FLUSHDB | Deletes all database entries |

## Example Usage

```text
SET name Ethan
GET name
EXISTS name
DEL name
EXIT
```

## Internal Testing

Run the automated tests with:

```bash
python -m unittest discover -v
```

The tests validate basic operations, persistence,
transactions, expiration, lists, hashes, counters,
and command-line interaction.

## Code Quality

Run the Ruff linter:

```bash
python -m ruff check .
```

Check code formatting:

```bash
python -m ruff format --check .
```

## Continuous Integration

GitHub Actions automatically runs the internal tests,
code linting, and formatting checks whenever changes
are pushed to the repository.

## Black-Box Testing

The database is designed to accept piped commands
through standard input for automated testing.

Gradebot test suite: project

Database execution command:

```bash
python main.py
```

The Gradebot results screenshot will be included in
the repository as gradebot_screenshot.png.

