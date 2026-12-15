"""Figure ledger v1: compare two independently transcribed records. No SVG or semantic inference."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

UNDIRECTED = {"undirected", "leader"}
KINDS = {"data", "control", "residual", "axis"} | UNDIRECTED


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        result[key] = value
    return result


def ledger(spec):
    """Return all named endpoints and a typed edge multiset, including parallel edges."""
    if not isinstance(spec, dict) or set(spec) != {"nodes", "edges"}:
        raise ValueError("Expected exactly nodes and edges")
    ids, links = spec["nodes"], spec["edges"]
    if not isinstance(ids, list) or not ids or not isinstance(links, list):
        raise ValueError("Require a nonempty node list and an edge list")
    if any(not isinstance(i, str) or not i or not i.isprintable() or i.strip() != i for i in ids):
        raise ValueError("Require nonempty, printable node IDs without outer whitespace")
    nodes = set(ids)
    if len(ids) != len(nodes):
        raise ValueError("Duplicate node ID")
    edges = Counter()
    for i, row in enumerate(links):
        if not isinstance(row, list) or len(row) != 3 or not all(isinstance(v, str) for v in row):
            raise ValueError(f"Edge {i}: expected [kind, source, target]")
        kind, a, b = row
        if kind not in KINDS or a not in nodes or b not in nodes:
            raise ValueError(f"Edge {i}: unknown kind or undeclared endpoint")
        if kind in UNDIRECTED and a > b:
            a, b = b, a
        edges[kind, a, b] += 1
    return nodes, edges


def compare(reference, drawing):
    wanted, expected = ledger(reference)
    seen, actual = ledger(drawing)
    return {
        "missing_nodes": sorted(wanted - seen),
        "extra_nodes": sorted(seen - wanted),
        "missing_edges": sorted((expected - actual).elements()),
        "extra_edges": sorted((actual - expected).elements()),
    }


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("reference", type=Path)
    args.add_argument("drawing", type=Path)
    parsed = args.parse_args(argv)
    try:
        if parsed.reference.samefile(parsed.drawing):
            raise ValueError("Use independent reference and drawing ledgers, not the same file")
        result = compare(*(json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
                           for p in (parsed.reference, parsed.drawing)))
    except (OSError, ValueError) as exc:
        print(f"Invalid ledger: {exc}", file=sys.stderr)
        return 2
    mismatch = any(result.values())
    print(json.dumps({"status": "DIFFERENT" if mismatch else "LEDGERS_MATCH",
                      **result}, ensure_ascii=False, indent=2))
    return int(mismatch)


if __name__ == "__main__":
    sys.exit(main())
