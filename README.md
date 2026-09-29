# veccache-cli

A single-file SQLite cache for text-to-vector responses. The first time a string is
embedded the vector is stored; every later lookup is a hash match on normalized text,
so repeated prompts never hit the embedding service twice.

## Quick start

```console
$ python -m veccache.cli put "the quick brown fox" --vector 0.12,-0.44,0.91 --db cache.db
{"key": "9f2c1d...", "dim": 3}

$ python -m veccache.cli get "the quick brown fox" --db cache.db
{"vector": [0.12, -0.44, 0.91], "dim": 3, "model": "default"}

$ python -m veccache.cli get "an unseen sentence" --db cache.db
miss
```

A miss exits 1, so the command composes with a shell fallback:

```sh
python -m veccache.cli get "$TEXT" --db cache.db || python embed_and_store.py "$TEXT"
```

## How it works

The key is the sha256 of the model name, a NUL separator, and the normalized text.
Normalization collapses every run of whitespace to one space, so reflowed prompts and
trailing newlines reuse the same row. Vectors live as JSON text beside their dimension
and creation time; nothing outside the standard library is involved.

## Options

| Flag | Default | Purpose |
| --- | --- | --- |
| `--db PATH` | `cache.db` | SQLite file, created on first write |
| `--model NAME` | `default` | Namespace mixed into the cache key |
| `--ttl SECONDS` | none | Expiry window applied on `put` |
| `--vector LIST` | required for `put` | Comma or space separated floats |

Commands are `get TEXT`, `put TEXT --vector ...`, `stats`, and `purge`.

## Output and exit codes

`get` prints one JSON object with `vector`, `dim` and `model`; `put` prints the new
key and dimension; `stats` prints entry counts; `purge` prints how many expired rows
were removed.

| Exit | Meaning |
| --- | --- |
| 0 | Command succeeded |
| 1 | `get` found no live entry |
| 2 | Invalid arguments or an empty vector |

## Project layout

```text
src/veccache/store.py   cache, hashing, schema
src/veccache/cli.py     argparse front end
tests/                  unittest suites for store and CLI
```

## Development

```sh
python -m unittest discover -s tests -v
python -m compileall -q src
```

## Limitations

Rows are never evicted unless you pass `--ttl` or run `purge`, and the table is a plain
key/value map with no vector search. `stats` reports the largest stored dimension rather
than a per-model breakdown. Concurrent writers rely on SQLite locking, so keep the file
on a local disk.
