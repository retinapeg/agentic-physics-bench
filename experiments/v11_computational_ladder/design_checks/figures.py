"""Publication figures. Vector marks and selectable text, generated from local evidence."""
import argparse
import csv
import math
from html import escape

from .common import DEV, FAMILIES, HERE, LEVELS, stream
from .run import cell_path, read_rows
from .trial import prepare

INK = "#142e42"
SUB = "#455e70"
MUTED = "#eaf0f3"
GRID = "#c9d5dc"
BLUE = "#006c9e"
RUST = "#b44815"
TEAL = "#006556"
PAPER = "#ffffff"
FAMILY = ("Ising lattice", "Spin quench", "Open qubits", "Classical motion", "Bound states")
LABELS = (
    ("4 × 1|chain · u", "2 × 3|open · u", "2 × 4|open · u", "3 × 3|open · c", "3 × 3|torus · c",
     "4 × 4|torus · c", "4 × 4|Fisher zero", "4 × 5|Fisher zero", "4 × 6|Fisher zero"),
    ("2 spins|uniform", "3 spins|alternating", "3 spins|general", "4 spins|alternating",
     "4 spins|general", "6 spins|general", "8 spins|general", "9 spins|general", "10 spins|general"),
    ("1 qubit|decay", "1 qubit|resonant", "1 qubit|detuned", "1 qubit|dephasing", "1 qubit|both effects",
     "2 qubits|coupled", "3 qubits|coupled", "3 qubits|longer drive", "3 qubits|stronger J"),
    ("Pendulum|1–2.2°", "Pendulum|45–90°", "Pendulum|100–125°", "Pendulum|130–155°",
     "Duffing|free", "Duffing|driven", "Orbit|mild", "Orbit|moderate", "Orbit|eccentric"),
    ("Harmonic|n = 0–3", "Quartic|weak", "Quartic|mild", "Quartic|moderate", "Mixed well|n = 0",
     "Asymmetric|n = 2–4", "Splitting|1.0–1.25", "Splitting|1.25–1.5", "Splitting|1.5–1.8"),
)


class SVG:
    def __init__(self, w, h, title, desc):
        self.w = w
        self.items = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            'role="img" aria-labelledby="title desc" font-family="Arial, Helvetica, sans-serif">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>',
        ]
        self.rect(0, 0, w, h, PAPER)
        self.text(36, 47, title, 33, INK, 700)
        self.text(37, 80, desc, 19, SUB)

    def text(self, x, y, label, size=16, color=INK, weight=400, align="start"):
        self.items.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" '
                          f'fill="{color}" text-anchor="{align}">{escape(str(label))}</text>')

    def rect(self, x, y, w, h, color):
        self.items.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{color}"/>')

    def line(self, x, y, endx, endy, color=GRID, width=1, dash=""):
        self.path([(x, y), (endx, endy)], color, width, dash)

    def path(self, points, color, width=2, dash=""):
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        pat = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{width}"'
                          f' stroke-linejoin="round"{pat}/>')

    def dot(self, x, y, color, r, tip="", square=False):
        shape = (f'rect x="{x-r:.2f}" y="{y-r:.2f}" width="{2*r}" height="{2*r}"' if square
                 else f'circle cx="{x:.2f}" cy="{y:.2f}" r="{r}"')
        closing = "rect" if square else "circle"
        self.items.append(f'<{shape} fill="{color}" stroke="white" stroke-width="1.3">'
                          f'<title>{escape(tip)}</title></{closing}>')

    def render(self):
        return "\n".join(self.items+["</svg>\n"])


def _read(source, name):
    with (source/(name+".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _role(s):
    return f"L{LEVELS[s]}" if s in LEVELS else "Bridge" if s < 5 else "Reserve"


def _header(g, left, dx, top):
    for step in range(1, 10):
        center = left + (step-.5)*dx
        fixed = step in LEVELS
        g.rect(center-dx/2+1, top, dx-2, 51, INK if fixed else MUTED)
        g.text(center, top+20, f"S{step}", 15, PAPER if fixed else SUB, 400, "middle")
        g.text(center, top+41, _role(step), 17, PAPER if fixed else INK, 700, "middle")


def ladder(source):
    times = {(r["family"], int(r["step"]), r["operation"]): float(r["median_ms"])
             for r in _read(source, "times") if r["selected"] == "1"}
    g = SVG(1440, 1220, "The computational ladder across five physics families",
            "Median reference time in milliseconds on a logarithmic scale. Each step uses 2,000 development draws.")
    left, dx = 242, 129
    for x, color, label, square in [(43, BLUE, "Method A", False), (222, RUST, "Method B", True)]:
        g.line(x, 114, x+47, 114, color, 3, "7 4" if square else "")
        g.dot(x+24, 114, color, 6, label, square)
        g.text(x+60, 120, label, 18, INK, 700)
    g.text(425, 120, "Dark columns mark the five starting levels. The other four positions allow calibration.", 18, SUB)
    _header(g, left, dx, 142)
    g.text(36, 176, "Time per solve (ms)", 17, SUB, 700)
    for i, f in enumerate(FAMILIES):
        top = 205+184*i
        midline = top + 54
        g.text(36, midline-14, f, 17, SUB, 700)
        g.text(36, midline+12, FAMILY[i], 19, INK, 700)
        def y(t):
            return top+105-26*(math.log10(t)+2.3)
        for t in (.01, .1, 1, 10):
            g.line(left, y(t), left+9*dx, y(t), GRID)
            g.text(left-12, y(t)+5, f"{t:g}", 15, SUB, 400, "end")
        for j in range(9):
            x = left+dx*(j+.5)
            title, detail = LABELS[i][j].split("|")
            g.text(x, top+134, title, 17, INK, 700, "middle")
            g.text(x, top+155, detail, 16, SUB, 400, "middle")
        for key, color in (("a", BLUE), ("b", RUST)):
            vals = [times[f, j, key] for j in range(1, 10)]
            offset = -5 if key == "a" else 5
            points = [(left+dx*(j+.5)+offset, y(t)) for j, t in enumerate(vals)]
            g.path(points, color, 3, "8 5" if key == "b" else "")
            for j, (x, cy) in enumerate(points):
                if not top-4 < cy < top+112:
                    raise ValueError("Time outside plotting range")
                g.dot(x, cy, color, 6, f"{f} S{j+1} · {key.upper()} · {vals[j]:.4g} ms", key == "b")
        g.line(36, top+172, 1404, top+172, GRID)
    g.text(36, 1144, "u is energy per spin and c is heat capacity per spin. Splitting labels give the barrier depth in units of ℏω.", 17, SUB)
    g.text(36, 1172, "Times include the nominal solve and B’s text parsing. Conditioning, shortcut tests and extra quadrature are separate.", 17, SUB)
    g.text(36, 1200, "Reference cost depends on the algorithm and hardware. Model difficulty remains unmeasured.", 17, INK, 700)
    return g.render()


def _color(v):
    # Square-root scaling separates small percentages. The values are printed too.
    p = min(1., math.sqrt(v/50))
    c = tuple(round(x+(y-x)*p) for x, y in zip((240, 245, 246), (0, 77, 72)))
    return "#" + "".join(f"{x:02x}" for x in c), PAPER if p > .64 else "#071723"


def _percent(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def gates(source):
    data = {(r["family"], int(r["step"])): r for r in _read(source, "steps") if r["selected"] == "1"}
    g = SVG(1340, 978, "Which steps lose the most candidates?",
            "Percent of all 2,000 raw draws per step in the selected design. The denominator includes every rejection.")
    left, dx = 234, 119
    g.text(36, 118, "Percent of draws", 17, SUB, 700)
    for i, v in enumerate([0, 1, 5, 10, 25, 50]):
        shade, ink = _color(v)
        x = left+75*i
        g.rect(x, 95, 73, 32, shade)
        g.text(x+36, 117, f"{v}%", 16, ink, 700, "middle")
    g.text(710, 118, "Square-root colour scale to distinguish small rates", 16, SUB)
    for panel, (key, title) in enumerate([
        ("rejection_rate", "A     Rejected by any design check"),
        ("max_pass_rate", "B     Most successful single shortcut, measured before exclusion"),
    ]):
        top = 180+359*panel
        g.text(36, top, title, 22, INK, 700)
        _header(g, left, dx, top+16)
        for i, f in enumerate(FAMILIES):
            y = top+69+47*i
            g.text(36, y+29, f, 16, SUB, 700)
            g.text(75, y+29, FAMILY[i], 18, INK, 700)
            for step in range(1, 10):
                x = left+dx*(step-1)
                v = 100*float(data[f, step][key])
                shade, ink = _color(v)
                g.rect(x+1, y, dx-2, 45, shade)
                g.text(x+dx/2, y+29, _percent(v), 19, ink, 700 if v >= 10 else 400, "middle")
    g.line(36, 872, 1304, 872)
    g.text(36, 902, "A step losing more than 50% of draws requires a narrower range. A shortcut reaching 25% at L3–L5 triggers tighter tolerance.", 17, INK)
    g.text(36, 930, "A shortcut succeeds within one tolerance and excludes a draw within two. Multiple reasons can apply to the same draw.", 17, SUB)
    g.text(36, 958, "L1 and L2 test trivial values only. F4 uses the tighter tolerance and the revised orbit range.", 17, SUB)
    return g.render()


def orbit(source, evidence):
    records = [r for r in _read(source, "steps") if r["family"] == "F4" and r["step"] == "7"]
    if [r["split"] for r in records] != [DEV, "dev-recheck", "dev-narrow"]:
        raise ValueError("Unexpected revision path for the orbit plot")
    g = SVG(1360, 790, "The circular approximation triggered both orbit revisions",
            "The original L5 orbit step crossed both thresholds. Each subsequent pass used 2,000 fresh development draws.")
    g.text(36, 132, "A     Original orbit parameters", 22, INK, 700)
    g.text(760, 132, "B     Outcome by design pass", 22, INK, 700)
    colors = (RUST, "#9b78b4", BLUE)
    for i, (label, x) in enumerate([("Within τ", 48), ("Between τ and 2τ", 193), ("Beyond 2τ", 420)]):
        g.dot(x, 171, colors[i], 6, label)
        g.text(x+15, 177, label, 17, SUB)
    x0, y0, dx, dy = 108, 234, 550, 372
    def xcoord(v):
        return x0+dx*(v-1.35)/.5
    def ycoord(v):
        return y0+dy*(.07-v)/.03
    g.text(108, 212, "Perturbation strength  ε / (k × periapsis²)", 17, SUB, 700)
    for v in [1.35, 1.45, 1.55, 1.65, 1.75, 1.85]:
        x = xcoord(v)
        g.line(x, y0, x, y0+dy)
        g.text(x, y0+dy+29, f"{v:.2f}", 16, SUB, 400, "middle")
    for v in [.04, .045, .05, .055, .06, .065, .07]:
        y = ycoord(v)
        g.line(x0, y, x0+dx, y)
        g.text(x0-14, y+6, f"{v:.3f}", 16, SUB, 400, "end")
    g.text(x0+dx/2, y0+dy+64, "Apoapsis / periapsis", 17, SUB, 700, "middle")
    for row in read_rows(cell_path(evidence, "F4", 7, DEV)):
        rng = stream("F4", 7, DEV, row["seed"])
        _, p, _ = prepare("F4", 7, rng, row["seed"], 1e-3)
        err = abs(row["shortcuts"]["circular"]-row["a"])/row["tau"]
        shade = colors[0 if err <= 1 else 1 if err <= 2 else 2]
        x = xcoord(p["r_max"]/p["r_min"])
        y = ycoord(p["epsilon"]/(p["k"]*p["r_min"]**2))
        g.items.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.55" fill="{shade}"/>')
    x1, x2, y1, y2 = xcoord(1.7), xcoord(1.85), ycoord(.07), ycoord(.06)
    g.path([(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)], INK, 3)
    g.text((x1+x2)/2, y1-15, "Revised range", 17, INK, 700, "middle")

    for i, (rec, title) in enumerate(zip(records, ["Original range", "Tighter tolerance", "Tighter and narrower"])):
        y = 199+i*159
        g.text(760, y, title, 20, INK, 700)
        g.text(1321, y, f"τ = {100*float(rec['tolerance']):g}% relative", 16, SUB, 400, "end")
        for j, (name, key, gate) in enumerate([("Best shortcut", "max_pass_rate", 25), ("All rejections", "rejection_rate", 50)]):
            cy = y+39+j*39
            v = 100*float(rec[key])
            color = RUST if (v >= gate if j == 0 else v > gate) else TEAL
            g.text(760, cy+6, name, 17, SUB)
            g.rect(895, cy-8, 335, 16, MUTED)
            g.rect(895, cy-8, 3.35*v, 16, color)
            boundary = 895+3.35*gate
            g.line(boundary, cy-14, boundary, cy+14, INK, 2)
            g.text(1321, cy+6, f"{v:.2f}%", 18, color, 700, "end")
        if i < 2:
            g.line(760, y+114, 1322, y+114)
    g.text(760, 659, "Ticks mark 25% shortcut success and 50% rejection.", 17, SUB)
    g.line(36, 708, 1324, 708)
    hits = int(records[0]["most_hits"])
    g.text(36, 740, f"Originally, {hits} of 2,000 draws were within one tolerance. The trigger was 500. Tightening applied to all nine F4 steps.", 18, INK, 700)
    g.text(36, 770, "Points use displayed values. The outlined range applies before rounding. This is a numerical design check with no model responses.", 17, SUB)
    return g.render()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables", default="tables")
    parser.add_argument("--evidence", default="evidence")
    parser.add_argument("--output", default="figures")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source, out = HERE/args.tables, (HERE/args.output).resolve()
    if HERE not in out.parents:
        parser.error("Expected a child directory")
    figures = {"ladder": ladder(source), "gates": gates(source), "orbit": orbit(source, HERE/args.evidence)}
    if not args.check:
        out.mkdir(exist_ok=True, parents=True)
    for name, content in figures.items():
        path = out/(name+".svg")
        if args.check:
            if path.read_text() != content:
                raise ValueError(f"Stale figure {name}")
        else:
            path.write_text(content)
    print(f"{'Verified' if args.check else 'Wrote'} {len(figures)} vector figures.")


if __name__ == "__main__":
    main()
