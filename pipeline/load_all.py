import argparse
from pathlib import Path

from load_month import load_month

parser = argparse.ArgumentParser()
parser.add_argument("folder")
parser.add_argument("--db", default="pipeline.duckdb")
parser.add_argument("--reverse", action="store_true")
parser.add_argument("--limit", type=int, default=None)
args = parser.parse_args()

files = sorted(Path(args.folder).glob("VUVL_dockets_*.csv"), reverse=args.reverse)
if args.limit:
    files = files[: args.limit]

print(f"Found {len(files)} files, loading into {args.db}")
for f in files:
    r = load_month(str(f), args.db)
    print(f"{f.name}: read {r['read']}, loaded {r['loaded']}, set aside {r['set_aside']}")