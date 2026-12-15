"""Offline ledger tests; no paper artwork or access to a model is required."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from compare_topology import compare, ledger, main


def graph(*edges):
    return {"nodes": ["in", "projection", "gate", "out"], "edges": list(edges)}


class TopologyTests(unittest.TestCase):
    def test_same_counts_different_adjacency(self):
        ref = graph(["data", "in", "projection"], ["data", "gate", "out"])
        out = graph(["data", "in", "gate"], ["data", "projection", "out"])
        self.assertEqual(len(compare(ref, out)["missing_edges"]), 2)

    def test_direction_for_each_typed_arrow(self):
        for kind in ["data", "control", "residual", "axis"]:
            with self.subTest(kind=kind):
                d = compare(graph([kind, "in", "gate"]), graph([kind, "gate", "in"]))
                self.assertEqual(d["extra_edges"], [(kind, "gate", "in")])

    def test_order_does_not_change_links(self):
        ref = graph(["leader", "projection", "gate"], ["undirected", "gate", "in"])
        out = graph(["undirected", "in", "gate"], ["leader", "gate", "projection"])
        out["nodes"].reverse()
        self.assertFalse(any(compare(ref, out).values()))

    def test_leader_cannot_replace_residual(self):
        d = compare(graph(["residual", "in", "gate"]), graph(["leader", "in", "gate"]))
        self.assertEqual(d["missing_edges"], [("residual", "in", "gate")])

    def test_isolated_node_is_not_silently_dropped(self):
        reduced = graph()
        reduced["nodes"].remove("projection")
        self.assertEqual(compare(graph(), reduced)["missing_nodes"], ["projection"])

    def test_parallel_edges_and_loops(self):
        edge = ["data", "in", "in"]
        self.assertEqual(compare(graph(edge), graph(edge, edge))["extra_edges"], [tuple(edge)])

    def test_reject_invalid_ledgers(self):
        for bad in [{}, graph(["bad", "in", "gate"]), graph(["data", "in", "other"]),
                    graph(["data", "in"]), graph(1), {"nodes": ["A", "A"], "edges": []},
                    {"nodes": [], "edges": []}, {"nodes": [" "], "edges": []}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ledger(bad)

    def test_cli_statuses_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            a, b = Path(tmp) / "a.json", Path(tmp) / "b.json"
            a.write_text(json.dumps(graph()), encoding="utf-8")
            b.write_text(json.dumps(graph()), encoding="utf-8")
            self.assertEqual(main([str(a), str(b)]), 0)
            self.assertEqual(main([str(a), str(a)]), 2)
            b.write_text(json.dumps(graph(["control", "in", "gate"])), encoding="utf-8")
            self.assertEqual(main([str(a), str(b)]), 1)
            b.write_text('{"nodes":["wrong"],"nodes":["in"],"edges":[]}', encoding="utf-8")
            self.assertEqual(main([str(a), str(b)]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
