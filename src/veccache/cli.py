"""Command line front end for the vector response cache."""

from __future__ import annotations

import argparse
import json
import sys

from .store import DEFAULT_DB, DEFAULT_MODEL, Cache


def parse_vector(raw: str) -> list[float]:
    parts = [chunk for chunk in raw.replace(",", " ").split() if chunk]
    if not parts:
        raise argparse.ArgumentTypeError("vector must contain at least one number")
    try:
        return [float(part) for part in parts]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid number in vector: {exc}") from exc


def common_options() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--db", default=DEFAULT_DB, help="sqlite file (default: %(default)s)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="model namespace for the key")
    parser.add_argument("--ttl", type=float, default=None, help="entry lifetime in seconds")
    return parser


def build_parser() -> argparse.ArgumentParser:
    common = common_options()
    parser = argparse.ArgumentParser(
        prog="veccache",
        description="Cache text-to-vector responses in SQLite.",
        parents=[common],
    )
    sub = parser.add_subparsers(dest="command", required=True)

    get = sub.add_parser("get", parents=[common], help="look up a cached vector")
    get.add_argument("text")

    put = sub.add_parser("put", parents=[common], help="store a vector for a text")
    put.add_argument("text")
    put.add_argument("--vector", type=parse_vector, required=True)

    sub.add_parser("stats", parents=[common], help="summarize cache contents")
    sub.add_parser("purge", parents=[common], help="remove expired entries")
    return parser


def run(args: argparse.Namespace) -> int:
    with Cache(args.db, model=args.model, ttl=args.ttl) as cache:
        if args.command == "get":
            entry = cache.get(args.text)
            if entry is None:
                print("miss", file=sys.stderr)
                return 1
            payload = {"vector": entry["vector"], "dim": entry["dim"], "model": entry["model"]}
            print(json.dumps(payload))
            return 0
        if args.command == "put":
            key = cache.put(args.text, args.vector)
            print(json.dumps({"key": key, "dim": len(args.vector)}))
            return 0
        if args.command == "stats":
            print(json.dumps(cache.stats(), indent=2, sort_keys=True))
            return 0
        print(json.dumps({"removed": cache.purge()}))
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except ValueError as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
