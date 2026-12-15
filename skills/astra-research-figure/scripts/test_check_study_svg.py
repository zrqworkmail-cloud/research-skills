import unittest
from xml.etree import ElementTree as ET
from check_study_svg import inspect_svg


GOOD = """<svg xmlns="http://www.w3.org/2000/svg" id="page" width="85mm" height="42.5mm"
 viewBox="0 0 510 255" data-kind="inspired" data-evidence="synthetic">
 <title id="t">Toy</title><desc id="d">Invented. https://example.org/paper</desc>
 <g id="panel"><circle id="dot" cx="150" cy="120" r="12" fill="#113355"/>
 <text id="label" x="10" y="20" font-size="16" font-family="sans-serif">Sample</text></g>
</svg>"""


class StudyTests(unittest.TestCase):
    def read(self, content, mm=85, pt=7):
        return inspect_svg(content.encode(), mm, pt)

    def reject(self, old, new):
        self.assertIn(old, GOOD)
        with self.assertRaises((ValueError, ET.ParseError)):
            self.read(GOOD.replace(old, new, 1))

    def test_declared_size(self):
        r = self.read(GOOD)
        self.assertEqual((r["status"], r["text_count"], r["mark_count"]), ("PROFILE_OK", 1, 1))
        self.assertAlmostEqual(r["minimum_font_pt"], 16*85*72/25.4/510, places=7)

    def test_smaller_column(self):
        r = self.read(GOOD, mm=65)
        self.assertEqual(r["below_minimum"], ["label"])
        self.assertEqual(r["status"], "CHECK_SIZE")

    def test_duplicate_ids(self):
        self.reject('id="dot"', 'id="label"')

    def test_no_live_label(self):
        self.reject("Sample", "   ")
        self.reject('font-family="sans-serif"', 'fill="none"')

    def test_provenance(self):
        self.reject('data-kind="inspired"', 'data-kind="redraw"')
        self.reject("https://example.org/paper", "not sourced")
        self.reject('data-evidence="synthetic"', "")

    def test_svg_geometry(self):
        self.reject("85mm", "100%")
        self.reject("42.5mm", "44mm")
        self.reject("510 255", "510 255 7")
        self.reject('r="12"', 'r="NaN"')

    def test_no_unsupported_markup(self):
        for tag in ("script", "image", "foreignObject", "use", "style", "svg", "filter", "pattern"):
            with self.subTest(tag=tag):
                self.reject("</svg>", f'<{tag} id="x"/></svg>')

    def test_no_directives(self):
        self.reject("<svg", '<!DOCTYPE svg [<!ENTITY a "B">]><svg')
        self.reject("<svg", '<?xml-stylesheet href="a.css"?><svg')

    def test_no_indirect_resources(self):
        for x in ('href="a"', 'onload="x"', 'style="display:none"', 'transform="scale(.2)"',
                  'opacity="0"', 'display="none"', 'visibility="hidden"'):
            with self.subTest(attribute=x):
                self.reject('id="panel"', 'id="panel" ' + x)
        self.reject("#113355", "url(#grad)")
        self.reject("sans-serif", "url(a)")

    def test_font_scale(self):
        for size in ("0", "10pt", "-12", "Infinity", "nan"):
            self.reject('font-size="16"', f'font-size="{size}"')

    def test_no_drawn_labels_only(self):
        self.reject('<circle id="dot" cx="150" cy="120" r="12" fill="#113355"/>', "")


if __name__ == "__main__":
    unittest.main()
