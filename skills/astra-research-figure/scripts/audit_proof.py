"""Check a labelled SVG against a fresh Inkscape --query-all CSV. No rendering or inference."""
import argparse
import csv
import hashlib
import io
import itertools
import json
import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
SCALE = {"px": 1, "pt": 96 / 72, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96}


def positive(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Expected a positive, finite number")
    return value


def pixels(value):
    match = re.fullmatch(r"([0-9]*\.?[0-9]+)(pt|mm|cm|in|px)?", value or "")
    if not match:
        raise ValueError("Use absolute SVG width and height, not percent or CSS sizing")
    return positive(positive(match[1]) * SCALE[match[2] or "px"])


def boxes(data):
    result = {}
    for row in csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True):
        if len(row) != 5 or not row[0] or row[0] in result:
            raise ValueError("Expect unique id,x,y,width,height rows without header")
        x, y, w, h = map(float, row[1:])
        if w < 0 or h < 0 or not all(math.isfinite(v) for v in [x, y, x+w, y+h]):
            raise ValueError("Invalid bounding box")
        result[row[0]] = (x, y, x+w, y+h)
    return result


def overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def audit(svg, bounds, widths):
    raw = svg.decode("utf-8-sig")
    if re.search(r"<!DOCTYPE|<!ENTITY", raw, re.I):
        raise ValueError("DTD and entity declarations are not supported")
    root = ET.fromstring(raw)
    if root.tag != SVG + "svg":
        raise ValueError("Expected an SVG document")
    w, h = (pixels(root.get(k)) for k in ["width", "height"])
    ids = [t.get("id") for t in root.iter() if "id" in t.attrib]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate SVG ID")
    texts = list(root.iter(SVG + "text"))
    formulas = [g for g in root.iter(SVG + "g") if (g.get("data-tex") or g.get("data-latex"))
                and g.find(".//" + SVG + "text") is None]
    arrows = [v for v in root.iter() if v.get("id", "").startswith("arrow-")
              or v.get("data-role") == "arrow"]
    if not texts:
        raise ValueError("No editable text found; manual review required")
    if any(not e.get("id") for e in texts + formulas + arrows):
        raise ValueError("All audited text, formula groups and arrows require IDs")
    rects = boxes(bounds)
    labels = sorted(t.get("id") for t in texts + formulas)
    edges = sorted(a.get("id") for a in arrows)
    missing = sorted(set(labels + edges) - rects.keys())
    if missing:
        raise ValueError("Missing measured IDs: " + ", ".join(missing))
    outside, empty = [], []
    for key in labels + edges:
        x, y, X, Y = rects[key]
        if x < -.01 or y < -.01 or X > w + .01 or Y > h + .01:
            outside.append(key)
        if key in labels and (x == X or y == Y):
            empty.append(key)
    collisions = [(i, j) for i, j in itertools.combinations(labels, 2) if overlap(rects[i], rects[j])]
    contacts = [(i, j) for i in labels for j in edges if overlap(rects[i], rects[j])]
    widths = [positive(m) for m in widths]
    if not widths:
        raise ValueError("Provide at least one explicit print width")
    heights = {key: rects[key][3] - rects[key][1] for key in labels}
    minimum = min(heights.values())
    scales = []
    for width in widths:
        scale = positive(width * 72 / 25.4 / w)
        height = minimum * scale
        if not math.isfinite(height):
            raise ValueError("Invalid projected label height")
        scales.append({"width_mm": width, "pt_per_query_px": scale,
                       "min_label_box_height_pt": height})
    return {
        "status": "REVIEW_FLAGS" if outside or empty or collisions or contacts else "BOXES_CHECKED",
        "svg_sha256": hashlib.sha256(svg).hexdigest(), "csv_sha256": hashlib.sha256(bounds).hexdigest(),
        "editable_text_elements": len(texts), "source_backed_formula_groups": len(formulas),
        "identified_arrows": len(edges), "raster_elements": len(list(root.iter(SVG + "image"))),
        "outside": outside, "empty_label_boxes": empty,
        "label_intersections": collisions, "possible_arrow_contacts": contacts,
        "min_label_box_ids": [k for k, height in heights.items() if math.isclose(height, minimum)],
        "scales": scales,
        "limits": "Bounds only, not font size, attachment, actual ink overlap or acceptance. "
                  "No identified arrows means unmeasured. Check SVG and CSV belong together.",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("svg", type=Path)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--width-mm", type=positive, nargs="+", required=True)
    args = ap.parse_args(argv)
    try:
        report = audit(args.svg.read_bytes(), args.csv.read_bytes(), args.width_mm)
    except (OSError, ValueError, csv.Error, ET.ParseError) as exc:
        print(f"Cannot measure: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return int(report["status"] == "REVIEW_FLAGS")


if __name__ == "__main__":
    sys.exit(main())
