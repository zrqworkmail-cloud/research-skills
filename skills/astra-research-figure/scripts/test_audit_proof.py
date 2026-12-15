"""Small, neutral fixtures for the Astra print-boundary probe."""
import unittest
from audit_proof import audit

SVG = b'''<svg xmlns="http://www.w3.org/2000/svg" width="72pt" height="48pt" viewBox="0 0 72 48">
<text id="a">A</text><g id="m" data-tex="x_i"><path d="M0 0H1"/></g>
<g id="arrow-one"><polygon points="0,0 1,1 1,0"/></g></svg>'''
CSV = b'a,0,0,12,10\nm,18,0,12,10\narrow-one,31,0,10,5\n'


class ProofTests(unittest.TestCase):
    def test_two_widths_measure_boxes_not_font_sizes(self):
        r = audit(SVG, CSV, [25.4, 12.7])
        self.assertEqual(r["status"], "BOXES_CHECKED")
        self.assertEqual(r["source_backed_formula_groups"], 1)
        self.assertEqual(r["min_label_box_ids"], ["a", "m"])
        self.assertAlmostEqual(r["scales"][0]["min_label_box_height_pt"], 7.5)
        self.assertAlmostEqual(r["scales"][1]["min_label_box_height_pt"], 3.75)

    def test_review_flags_are_not_silent(self):
        r = audit(SVG, b'a,-1,0,13,10\nm,10,0,5,10\narrow-one,14,0,8,1\n', [85])
        self.assertEqual(r["outside"], ["a"])
        self.assertEqual(r["label_intersections"], [("a", "m")])
        self.assertEqual(r["possible_arrow_contacts"], [("m", "arrow-one")])
        self.assertEqual(r["status"], "REVIEW_FLAGS")

    def test_invalid_inputs(self):
        for svg, table in [(SVG, CSV + CSV), (SVG, CSV.splitlines()[0]),
                           (SVG, CSV.replace(b"12", b"nan")), (SVG.replace(b"72pt", b"100%"), CSV),
                           (SVG.replace(b'id="a"', b''), CSV), (b'<!DOCTYPE svg>' + SVG, CSV),
                           (SVG.replace(b'<text id="a">A</text>', b''), CSV)]:
            with self.subTest(table=table), self.assertRaises(ValueError):
                audit(svg, table, [85])
        for widths in ([], [0], [float("nan")], [1e308]):
            with self.subTest(widths=widths), self.assertRaises(ValueError):
                audit(SVG, CSV, widths)

    def test_math_with_live_text_is_not_double_counted(self):
        live = SVG.replace(b'<text id="a">A</text>', b'<g data-latex="A"><text id="a">A</text></g>')
        self.assertEqual(audit(live, CSV, [85])["source_backed_formula_groups"], 1)

    def test_unknown_arrow_coverage_is_visible(self):
        r = audit(SVG.replace(b'arrow-one', b'not-labelled'), CSV, [85])
        self.assertEqual(r["identified_arrows"], 0)
        self.assertIn("unmeasured", r["limits"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
