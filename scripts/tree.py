"""Draw narratives/family-tree.svg from records/. Usage: python scripts/tree.py"""
import re, sys, textwrap
from html import escape
from pathlib import Path
sys.dont_write_bytecode = True
import archive as A

W, H, GX, GY, M, TOP = 206, 140, 26, 84, 40, 118
MONTHS = "Jan. Feb. March April May June July Aug. Sept. Oct. Nov. Dec.".split()


def pretty(e):
    if e and e.endswith("~"): return "about " + pretty(e[:-1])
    m = re.fullmatch(r"(\d{4})(?:-(\d\d))?(?:-(\d\d))?", e or "")
    if not m: return None
    y, mo, d = m.groups()
    return y if not mo else f"{MONTHS[int(mo)-1]} {int(d)}, {y}" if d else f"{MONTHS[int(mo)-1]} {y}"


def facts(pid, data):
    """Birth and death lines. The most exact, best supported date wins; '?' marks a dispute."""
    out = []
    for kind, word in (("birth", "Born"), ("death", "Died")):
        for ev in data["event"].values():
            if ev["type"] != kind or not any(p["person"] == pid and p["role"] == "principal" for p in ev["participants"]): continue
            cl = [c for c in data["claim"].values() if c["subject"] == ev["id"] and c["status"] != "disproven"]
            ds = sorted((c for c in cl if c["property"] == "date" and pretty(c.get("date_edtf"))),
                        key=lambda c: (len(c["date_edtf"]), len(c["evidence"])), reverse=True)
            date = pretty(ds[0]["date_edtf"]) + ("?" if ds[0]["status"] == "disputed" else "") if ds else ", date unknown"
            place = data["place"].get(ev.get("place"), {}).get("name", "")
            out.append(f"{word} {date}".replace(" ,", ",") + (f", {', '.join(p for p in place.split(', ')[:3] if 'County' not in p and p != 'United States')}" if place else ""))
    return out


def main():
    root = Path(__file__).resolve().parent.parent
    data, errors = A.load()
    if errors: sys.exit("\n".join(errors))
    lay = A.parse((root / "narratives/family-tree.layout.yaml").read_text())
    pos = {p: (M + v["col"] * (W + GX), TOP + v["row"] * (H + GY)) for p, v in lay["people"].items()}
    hidden = [p for p in pos if A.is_private(p, data)]
    if hidden: sys.exit(f"living or unknown, refusing to draw: {hidden}")
    parents = {}
    for r in data["relationship"].values():
        if r["type"] == "parent_child" and r["from"] in pos and r["to"] in pos: parents.setdefault(r["to"], set()).add(r["from"])
    couples = {frozenset(f["partners"]) for f in data["family"].values() if set(f["partners"]) <= set(pos)} | {frozenset(v) for v in parents.values() if len(v) == 2}
    svg, mid = [], lambda p: pos[p][0] + W / 2

    def line(d, dash=False): svg.append(f'<path d="{d}" class="{"dash" if dash else "line"}"/>')

    def drop(ps, child, dash):
        x = sum(map(mid, ps)) / len(ps); y0 = pos[ps[0]][1] + (H / 2 if len(ps) == 2 else H); y1 = pos[child][1]
        line(f"M{x} {y0}V{y1-GY/2}H{mid(child)}V{y1}", dash)
    for c in couples:
        a, b = sorted(c, key=lambda p: pos[p][0]); line(f"M{pos[a][0]+W} {pos[a][1]+H/2}H{pos[b][0]}")
    for a, b in {tuple(i["parents"]) for i in lay["inferred_children"] if len(i["parents"]) == 2} - {tuple(sorted(c, key=lambda p: pos[p][0])) for c in couples}: line(f"M{pos[a][0]+W} {pos[a][1]+H/2}H{pos[b][0]}", True)
    for i in lay["inferred_children"]: drop(i["parents"], i["child"], True)
    weak = {i["child"] for i in lay["inferred_children"]}
    for child, ps in parents.items():
        if child in weak: continue
        # A marriage is not evidence of parentage: draw from both partners only if both are recorded.
        ps = next((sorted(c) for c in couples if c <= ps), sorted(ps)); drop(ps, child, False)
    g = lay.get("gap")
    if g:
        x, y = M + g["col"] * (W + GX), TOP + g["row"] * (H + GY); f = g["from"]
        line(f"M{mid(f)} {pos[f][1]+H}V{y}", True)
        svg.append(f'<rect x="{x}" y="{y}" width="{W}" height="{H-40}" rx="6" class="gap"/>')
        for n, t in enumerate(textwrap.wrap(g["text"], 26)): svg.append(f'<text x="{x+W/2}" y="{y+36+n*19}" class="f" text-anchor="middle">{escape(t)}</text>')
    for p, (x, y) in pos.items():
        label = data["person"][p]["label"]; unk = "unknown)" in label
        name = re.sub(r"\s*\(.*?\)", "", label); extra = facts(p, data)
        jobs = [c["value"] for c in data["claim"].values() if c["subject"] == p and c["property"] == "occupation" and c["status"] != "disproven"]
        if not extra and jobs: extra.append(jobs[0].split(";")[0])
        if unk: extra.append("Own name not yet known")
        if lay["people"][p].get("note"): extra.append(lay["people"][p]["note"])
        svg.append(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" rx="6" class="{"card unk" if unk else "card"}"/>')
        ty = y + 24
        for t in textwrap.wrap(name, 23): svg.append(f'<text x="{x+12}" y="{ty}" class="n">{escape(t)}</text>'); ty += 19
        ty += 2
        for e in extra:
            for t in textwrap.wrap(e, 30): svg.append(f'<text x="{x+12}" y="{ty}" class="f">{escape(t)}</text>'); ty += 16
        if ty - 16 > y + H - 4: sys.exit(f"{p}: text does not fit its card")
    off = [p for p in data["person"] if p not in pos and p not in lay["not_family"] and not A.is_private(p, data)]
    right = max(x for x, _ in pos.values()) + W + M
    bottom = max([y for _, y in pos.values()] + ([TOP + g["row"] * (H + GY) - 40] if g else [])) + H + 34
    foot = ["Solid line: stated in a source, or accepted by the owner. Dashed line or card: inferred, weakly sourced or missing. A question mark means sources disagree.",
            "No fact here has had human review yet." if not any(c.get("review") for c in data["claim"].values()) else "See the claim records for review status."]
    if off: foot += textwrap.wrap("Not placed yet: " + "; ".join(data["person"][p]["label"] for p in off), int((right - 2 * M) / 7))
    for n, t in enumerate(foot): svg.append(f'<text x="{M}" y="{bottom+n*20}" class="f">{escape(t)}</text>')
    hgt = bottom + len(foot) * 20 + 12
    css = ("text{font-family:Georgia,'Times New Roman',serif;fill:#1d2a2f}.t{font-size:32px;font-weight:bold}.n{font-size:16px;font-weight:bold}.f{font-size:13px}"
           ".card{fill:#fff;stroke:#2d5561;stroke-width:1.5}.unk{fill:#e6eef0;stroke-dasharray:5 4}.gap{fill:none;stroke:#a4472c;stroke-width:1.5;stroke-dasharray:5 4}"
           ".line,.dash{fill:none;stroke:#2d5561;stroke-width:2}.dash{stroke-dasharray:6 5}")
    (root / "narratives/family-tree.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {right:g} {hgt:g}" width="{right:g}" height="{hgt:g}"><title>{escape(lay["title"])}</title><style>{css}</style>'
        f'<rect width="100%" height="100%" fill="#f4f7f7"/><text x="{M}" y="62" class="t">{escape(lay["title"])}</text>' + "\n".join(svg) + "</svg>\n")
    print("wrote narratives/family-tree.svg")


main()
