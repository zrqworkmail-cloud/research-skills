"""Lint a deliberately narrow, editable, original study figure. Not a sanitizer."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
GEOMETRY = {
    "rect": "x y width height", "circle": "cx cy r", "line": "x1 y1 x2 y2",
    "polygon": "points", "polyline": "points",
}
ALLOWED = {
    "svg": "width height viewBox data-kind data-evidence aria-labelledby role",
    "g": "data-node data-from data-to data-role data-edge", "title": "", "desc": "",
    "text": "x y fill font-size text-anchor font-family font-weight",
    **{k: attrs + " fill stroke stroke-width stroke-dasharray stroke-linejoin"
       for k, attrs in GEOMETRY.items()},
}


def number(val, *, signed=False):
    if not re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", str(val)):
        raise ValueError("Expected a decimal number, no unit or exponent")
    v = float(val)
    if not math.isfinite(v) or (not signed and v <= 0):
        raise ValueError("Invalid numeric value")
    return v


def dimension(raw):
    if not raw or not raw.endswith("mm"):
        raise ValueError("This profile requires width and height in mm")
    return number(raw[:-2])


def inspect_svg(data, width_mm, min_pt):
    width_mm, min_pt = number(width_mm), number(min_pt)
    if len(data) > 2_000_000:
        raise ValueError("Study SVG exceeds 2 MB")
    payload = data.decode("utf-8-sig")
    rest = re.sub(r"^\s*<\?xml\s+version=['\x22]1\.0['\x22](?:\s+encoding=['\x22]utf-8['\x22])?\s*\?>", "", payload, count=1, flags=re.I)
    if "<!" in rest or "<?" in rest or "\x00" in rest:
        raise ValueError("No directives, entities, comments or processing instructions")
    root = ET.fromstring(rest)
    if root.tag != SVG + "svg" or root.get("data-kind") != "inspired":
        raise ValueError("Only original data-kind=inspired SVG studies are in scope")
    if root.get("data-evidence") not in {"analytic", "synthetic", "traceable"}:
        raise ValueError("Declare synthetic, analytic, or traceable evidence")
    w, h = dimension(root.get("width")), dimension(root.get("height"))
    x0, y0, vw, vh = [number(v, signed=True) for v in root.get("viewBox", "").split()]
    if x0 or y0 or min(vw, vh) <= 0 or not math.isclose(w/h, vw/vh, rel_tol=1e-5):
        raise ValueError("Require a zero-origin proportional viewBox")
    ids, labels, marks = set(), {}, 0
    for e in root.iter():
        kind = e.tag.removeprefix(SVG)
        eid = e.get("id", "")
        if kind not in ALLOWED or e.tag != SVG + kind or (kind == "svg" and e is not root):
            raise ValueError(f"Out-of-profile element: {kind}")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", eid) or eid in ids:
            raise ValueError("Every object requires a different stable ASCII ID")
        ids.add(eid)
        if set(e.attrib) - set(ALLOWED[kind].split()) - {"id"}:
            raise ValueError(f"Unexpected attribute on {eid}")
        if any(re.search(r"(?:url\s*\(|(?:data|https?|javascript):)", v, re.I) for v in e.attrib.values()):
            raise ValueError(f"Resource references are out of scope: {eid}")
        if (e.tail or "").strip() or (kind not in {"title", "desc", "text"} and (e.text or "").strip()):
            raise ValueError(f"Unexpected text near {eid}")
        if kind not in {"g", "svg"} and len(e):
            raise ValueError("No children inside shapes or labels")
        for attr in ("fill", "stroke"):
            if attr in e.attrib and not re.fullmatch(r"none|#[0-9A-Fa-f]{6}", e.get(attr)):
                raise ValueError(f"Use flat RGB on {eid}")
        if "stroke-width" in e.attrib:
            number(e.get("stroke-width"))
        if kind in GEOMETRY:
            marks += 1
            for attr in GEOMETRY[kind].split():
                if attr == "points":
                    numbers = [number(v, signed=True) for v in e.get("points", "").replace(",", " ").split()]
                    if len(numbers) % 2 or len(numbers) < (6 if kind == "polygon" else 4):
                        raise ValueError(f"Incomplete points: {eid}")
                else:
                    number(e.get(attr), signed=attr not in {"width", "height", "r"})
        if kind == "text":
            if not (e.text or "").strip() or not e.get("font-family", "").strip() or e.get("fill") == "none":
                raise ValueError(f"Empty, unfonted or unpainted label: {eid}")
            number(e.get("x"), signed=True)
            number(e.get("y"), signed=True)
            labels[eid] = number(e.get("font-size")) * width_mm * 72 / 25.4 / vw
            if not math.isfinite(labels[eid]):
                raise ValueError("Invalid projected font size")
    for key in ("title", "desc"):
        vals = root.findall(SVG + key)
        if len(vals) != 1 or not (vals[0].text or "").strip():
            raise ValueError("Require exactly one direct title and description")
    if not re.search(r"https://[^\s]+|doi:10\.\d{4,9}/\S+", root.findtext(SVG + "desc"), re.I):
        raise ValueError("Missing source pointer in desc")
    if not labels or not marks:
        raise ValueError("Need both live text and drawing marks")
    small = sorted(k for k, v in labels.items() if v < min_pt)
    return {"status": "CHECK_SIZE" if small else "PROFILE_OK",
            "sha256": hashlib.sha256(data).hexdigest(), "width_mm": width_mm,
            "minimum_requested_pt": min_pt, "minimum_font_pt": min(labels.values()),
            "text_count": len(labels), "mark_count": marks, "below_minimum": small,
            "limits": "No rendering, provenance validation, safety or scientific acceptance."}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("svg", type=Path)
    ap.add_argument("--width-mm", required=True)
    ap.add_argument("--min-pt", required=True)
    a = ap.parse_args(argv)
    try:
        report = inspect_svg(a.svg.read_bytes(), a.width_mm, a.min_pt)
    except (ValueError, OSError, ET.ParseError) as exc:
        print(f"Outside study profile: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, allow_nan=False, ensure_ascii=False, indent=2))
    return int(bool(report["below_minimum"]))


if __name__ == "__main__":
    sys.exit(main())
