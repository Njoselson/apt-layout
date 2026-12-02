"""Render a rooms.json spec to an SVG floor plan and print the area table.

Usage: python scripts/plan.py apartments/<slug>/rooms.json
  -> writes <slug>.png, metrics.json and updates rooms.json + apartments/metrics.csv
Room dims are metres; `range` is the [low, high] multiplier on each side length.
A room is a rect (x, y, w, h; sides top/bottom/left/right) or a `poly` [[x, y], ...]
whose windows/doors/open sides use edge indices (edge i = point i -> point i+1).
"""
import json
import subprocess
import sys
from pathlib import Path

PX = 50  # pixels per metre
PAD = 60


def area(room):
    """Room area in m²; `poly` rooms ([[x, y], ...], metres) use the shoelace formula."""
    if "poly" in room:
        p = room["poly"]
        return abs(sum(p[i - 1][0] * q[1] - q[0] * p[i - 1][1] for i, q in enumerate(p))) / 2
    return room["w"] * room["h"]


def bounds(room):
    """(x0, y0, x1, y1) bounding box in metres."""
    if "poly" in room:
        xs, ys = zip(*room["poly"])
        return min(xs), min(ys), max(xs), max(ys)
    return room["x"], room["y"], room["x"] + room["w"], room["y"] + room["h"]


def edge_len(room, side):
    if "poly" in room:
        (x1, y1), (x2, y2) = room["poly"][side], room["poly"][(side + 1) % len(room["poly"])]
        return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    return room["h"] if side in ("left", "right") else room["w"]


def area_range(room):
    lo, hi = room.get("range", [1, 1])
    a = area(room)
    return a * lo * lo, a, a * hi * hi


def window_line(room, side, at, width):
    # Polygon rooms: side is an edge index (edge i runs from point i to point i+1)
    if "poly" in room:
        (x1, y1), (x2, y2) = room["poly"][side], room["poly"][(side + 1) % len(room["poly"])]
        L = edge_len(room, side)
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        return ((x1 + ux * at) * PX, (y1 + uy * at) * PX,
                (x1 + ux * (at + width)) * PX, (y1 + uy * (at + width)) * PX)
    x, y, w, h = (room[k] * PX for k in ("x", "y", "w", "h"))
    at, width = at * PX, width * PX
    if side == "top":
        return x + at, y, x + at + width, y
    if side == "bottom":
        return x + at, y + h, x + at + width, y + h
    if side == "left":
        return x, y + at, x, y + at + width
    return x + w, y + at, x + w, y + at + width


def render(spec):
    rooms = spec["rooms"]
    W = max(bounds(r)[2] for r in rooms) * PX + 2 * PAD
    H = max(bounds(r)[3] for r in rooms) * PX + 2 * PAD + 30
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-PAD} {-PAD - 30} {W} {H}" '
           f'font-family="system-ui,sans-serif">',
           f'<text x="0" y="-30" font-size="16" fill="currentColor">{spec["name"]}</text>']
    for r in rooms:
        a = area(r)
        if "poly" in r:
            pts = " ".join(f"{px * PX},{py * PX}" for px, py in r["poly"])
            out.append(f'<polygon points="{pts}" fill="var(--room, #f4f1ea)" stroke="currentColor" stroke-width="3"/>')
            x0, y0, x1, y1 = (v * PX for v in bounds(r))
            cx, cy = r.get("label_at", [(x0 + x1) / 2 / PX, (y0 + y1) / 2 / PX])
            cx, cy = cx * PX, cy * PX
            dims = f"{a:.1f} m²"
        else:
            x, y, w, h = (r[k] * PX for k in ("x", "y", "w", "h"))
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="var(--room, #f4f1ea)" '
                       f'stroke="currentColor" stroke-width="3"/>')
            cx, cy = x + w / 2, y + h / 2
            dims = f'{r["w"]:.1f} × {r["h"]:.1f} m · {a:.1f} m²'
        out.append(f'<text x="{cx}" y="{cy - 6}" font-size="12" text-anchor="middle" fill="currentColor">{r["name"]}</text>')
        out.append(f'<text x="{cx}" y="{cy + 10}" font-size="11" text-anchor="middle" fill="currentColor" '
                   f'opacity="0.7">{dims}</text>')
        for side, at, width in r.get("windows", []):
            x1, y1, x2, y2 = window_line(r, side, at, width)
            out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#4a90d9" stroke-width="7"/>')
        # Doors and open sides are drawn as gaps in the wall
        for side, at, width in r.get("doors", []):
            x1, y1, x2, y2 = window_line(r, side, at, width)
            out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="var(--room, #f4f1ea)" stroke-width="5"/>')
        for side in r.get("open", []):
            x1, y1, x2, y2 = window_line(r, side, 0.05, edge_len(r, side) - 0.1)
            out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="var(--room, #f4f1ea)" stroke-width="5"/>'
                       f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="currentColor" stroke-width="1" stroke-dasharray="4 4"/>')
    # Free text labels, e.g. floor names for a duplex drawn side by side
    for x, y, text in spec.get("labels", []):
        out.append(f'<text x="{x * PX}" y="{y * PX}" font-size="14" font-weight="600" fill="currentColor">{text}</text>')
    if "entrance" in spec:
        e = spec["entrance"]
        r = next(r for r in rooms if r["id"] == e["room"])
        x1, y1, x2, y2 = window_line(r, e["side"], e["at"], 0.9)
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#d9534f" stroke-width="7"/>'
                   f'<text x="{x1 - 70}" y="{(y1 + y2) / 2 + 4}" font-size="11" fill="#d9534f">entrance ▶</text>')
    # Scale bar: 1 m
    by = H - 2 * PAD - 20
    out.append(f'<line x1="0" y1="{by}" x2="{PX}" y2="{by}" stroke="currentColor" stroke-width="2"/>'
               f'<text x="{PX + 6}" y="{by + 4}" font-size="11" fill="currentColor">1 m</text>')
    out.append("</svg>")
    return "\n".join(out)


def table(spec):
    # Usable = rooms you live in (kitchen, living, bedrooms); rooms marked
    # "usable": false (hall, landing, bath, W/D, closets) count only toward the total.
    tot = [0.0, 0.0, 0.0]
    use = [0.0, 0.0, 0.0]
    print(f'{"room":26s} {"w×h (m)":>10s} {"m² low":>7s} {"likely":>7s} {"high":>7s}')
    for r in spec["rooms"]:
        lo, a, hi = area_range(r)
        tot = [tot[0] + lo, tot[1] + a, tot[2] + hi]
        if r.get("usable", True):
            use = [use[0] + lo, use[1] + a, use[2] + hi]
        mark = "" if r.get("usable", True) else " *"
        size = "polygon   " if "poly" in r else f'{r["w"]:4.1f}×{r["h"]:<4.1f} '
        print(f'{r["name"] + mark:26s} {size}  {lo:7.1f} {a:7.1f} {hi:7.1f}')
    print(f'{"usable (no * rooms)":26s} {"":10s} {use[0]:7.1f} {use[1]:7.1f} {use[2]:7.1f}')
    print(f'{"net floor area":26s} {"":10s} {tot[0]:7.1f} {tot[1]:7.1f} {tot[2]:7.1f}')
    g = [t * 1.08 for t in tot]
    print(f'{"gross (+8% walls)":26s} {"":10s} {g[0]:7.1f} {g[1]:7.1f} {g[2]:7.1f}')
    print(f'{"gross sq ft":26s} {"":10s} {g[0]*10.764:7.0f} {g[1]*10.764:7.0f} {g[2]*10.764:7.0f}')
    rng = lambda v: {"low": round(v[0], 1), "likely": round(v[1], 1), "high": round(v[2], 1)}
    return {"usable_m2": rng(use), "total_m2": rng(tot), "gross_m2": rng(g),
            "usable_sqft": round(use[1] * 10.764), "gross_sqft": round(g[1] * 10.764)}


def is_bedroom(r):
    return r["id"].startswith("br") or r["id"] == "master"


def metrics(spec):
    rooms, t = spec["rooms"], spec["totals"]
    beds = sorted((area(r) for r in rooms if is_bedroom(r)), reverse=True)
    social = sum(area(r) for r in rooms
                 if r.get("usable", True) and not is_bedroom(r))
    return {
        "name": spec["name"],
        "bedrooms": len(beds),
        "bathrooms": sum(0.5 if r["id"] == "halfbath" else 1 for r in rooms
                         if r["id"] in ("ensuite", "halfbath") or r["id"].startswith("bath")),
        "usable_m2": t["usable_m2"]["likely"],
        "usable_range_m2": [t["usable_m2"]["low"], t["usable_m2"]["high"]],
        "total_m2": t["total_m2"]["likely"],
        "gross_m2": t["gross_m2"]["likely"],
        "usable_sqft": t["usable_sqft"],
        "gross_sqft": t["gross_sqft"],
        "usable_pct": round(100 * t["usable_m2"]["likely"] / t["total_m2"]["likely"]),
        "living_kitchen_m2": round(social, 1),
        "largest_bedroom_m2": round(beds[0], 1) if beds else None,
        "smallest_bedroom_m2": round(beds[-1], 1) if beds else None,
    }


def write_index(root):
    """Collect every apartments/*/metrics.json into one comparison CSV."""
    cols = ["slug", "bedrooms", "bathrooms", "usable_m2", "total_m2", "gross_m2", "usable_sqft",
            "gross_sqft", "usable_pct", "living_kitchen_m2", "largest_bedroom_m2", "smallest_bedroom_m2"]
    rows = [",".join(cols)]
    for f in sorted(root.glob("*/metrics.json")):
        m = json.loads(f.read_text()) | {"slug": f.parent.name}
        rows.append(",".join(str(m.get(c, "")) for c in cols))
    (root / "metrics.csv").write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    path = Path(sys.argv[1])
    spec = json.loads(path.read_text())
    # Floor plan image named after the apartment folder, e.g. 1184-nostrand-ave.png
    png = path.parent / f"{path.parent.name}.png"
    subprocess.run(["rsvg-convert", "-b", "white", "-w", "1400", "-o", str(png)],
                   input=render(spec).encode(), check=True)
    # Write per-room areas and the totals back into the spec
    for r in spec["rooms"]:
        r["area_m2"] = round(area(r), 1)
    spec["totals"] = table(spec)
    path.write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
    m = metrics(spec)
    (path.parent / "metrics.json").write_text(json.dumps(m, indent=1) + "\n")
    write_index(path.parent.parent)
