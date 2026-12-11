"""CLI: python -m mockforge generate schema.sql --count 100 --format sql [--out seed.sql]"""
import argparse
import sys

from . import MockForgeError, RelationalSynthesizer


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mockforge")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="Synthesize seed rows from a SQL DDL file")
    g.add_argument("schema", help="Path to .sql DDL file")
    g.add_argument("--count", type=int, default=100)
    g.add_argument("--format", choices=["sql", "json", "csv"], default="sql")
    g.add_argument("--out", default=None, help="Write to file instead of stdout")
    g.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    with open(args.schema, encoding="utf-8") as f:
        ddl = f.read()
    synth = RelationalSynthesizer(seed=args.seed)
    try:
        output = synth.generate_from_ddl(ddl, count=args.count, fmt=args.format)
    except MockForgeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"wrote {args.out}")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
