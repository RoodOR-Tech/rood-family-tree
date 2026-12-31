"""Project status as one HTML page (build/dashboard.html) and as Markdown for GitHub.
Everything is counted from the records, so nothing here needs updating by hand."""
import datetime, re
from collections import Counter
from html import escape
from pathlib import Path

GITHUB = "https://github.com/RoodOR-Tech/rood-family-tree/blob/main/records/"
FOLDER = {"K": "conclusions", "Q": "questions", "H": "hypotheses", "C": "claims"}


def link(i):
    return f'<a href="{GITHUB}{FOLDER[i[0]]}/{i}.yaml">{i}</a>'


def count(data):
    """The numbers both outputs share."""
    claims = {i: c for i, c in data["claim"].items() if "superseded_by" not in c}
    missing = {i: t["missing"] for i, t in data["citation"].items()}

    def image_only(m):
        return bool(m) and all(re.search("image|machine", x, re.I) for x in m)

    def citation(c):
        ms = [missing[e["citation"]] for e in c["evidence"]]
        return "complete" if any(not m for m in ms) else "image" if any(map(image_only, ms)) else "more"
    drafts = {i: k for i, k in data["conclusion"].items() if "superseded_by" not in k}
    return {"claims": len(claims), "sources": len(data["source"]), "files": len(data["artifact"]),
            "people": sum("superseded_by" not in p for p in data["person"].values()),
            "cited": Counter(citation(c) for c in claims.values()),
            "image_citations": sum(map(image_only, missing.values())),
            "drafted": len({c for k in drafts.values() for c in k["claims"]}),
            "signed": sum("review" in c for c in claims.values()),
            "waiting": [i for i, k in drafts.items() if "review" not in k],
            "disputed": sum(c["status"] == "disputed" for c in claims.values()),
            "questions": [i for i, q in data["question"].items() if q["status"] == "open"],
            "hypotheses": [i for i, h in data["hypothesis"].items() if h["status"] == "open"]}


def plain(text):
    return re.sub(r"\s*\([A-Z]\d{6}(, [A-Z]\d{6})*\)", "", text)


def headline(n):
    if n["waiting"]:
        k = len(n["waiting"])
        return f"{k} conclusion{'s' * (k > 1)} waiting for a signature"
    return f"{n['signed']} of {n['claims']} claims verified"


def summary(data):
    n = count(data)
    rows = [("Claims recorded", n["claims"]), ("With a complete citation", n["cited"]["complete"]),
            ("Covered by a drafted conclusion", n["drafted"]), ("**Verified (signed by a person)**", f"**{n['signed']}**"),
            ("Claims where sources disagree", n["disputed"]), ("Open questions", len(n["questions"])),
            ("Open hypotheses", len(n["hypotheses"]))]
    out = [f"## {headline(n)}", "", "| | |", "|---|---:|"] + [f"| {a} | {b} |" for a, b in rows]
    if n["waiting"]:
        out += ["", "### Waiting for a signature"] + [
            f"- {i}: {plain(data['conclusion'][i]['statement'])}" for i in n["waiting"]]
    return "\n".join(out)


def ladder(data, layout):
    """The direct line, with how firm each step to the next generation is."""
    line = [p for p in layout.get("line", []) if p in data["person"]]
    weak = {(p, x["child"]) for x in layout.get("inferred_children", []) for p in x["parents"]}
    by_claim = {c: k for k in data["conclusion"].values() for c in k["claims"]}
    out = ""
    for a, b in zip(line, line[1:] + [None]):
        kind, note = "", "The furthest back so far"
        if b and (b, a) in weak:
            kind, note = "lik", "Likely, not proven"
        elif b:
            links = {i for i, r in data["relationship"].items() if r["from"] == b and r["to"] == a}
            found = [by_claim[i] for i, c in data["claim"].items() if c["subject"] in links and i in by_claim]
            if any("review" in k for k in found):
                kind, note = "ok", "Signed"
            elif found:
                kind, note = "sig", "Conclusion drafted, not signed"
            else:
                kind, note = "sig", "Stated in a source, not yet reviewed"
        out += f'<li class="{kind}"><b>{escape(data["person"][a]["label"])}</b><em>{note}</em></li>'
    return out


def page(data, root, parse):
    n, total = count(data), len(data["claim"]) or 1

    def bar(v, label, note, hot=""):
        return (f'<div class="fr {hot}"><b>{v}</b><div><span>{label}</span>'
                f'<i style="width:{v / total * 100:.1f}%"></i><small>{note}</small></div></div>')

    def items(ids, kind, field):
        return "".join(f"<li>{escape(plain(data[kind][i][field]))} {link(i)}</li>" for i in ids) or "<li>None.</li>"
    todo = []
    if n["waiting"]:
        todo.append(("Sign or reject the drafted conclusions", f"{len(n['waiting'])} are waiting. "
                     "Read the evidence, then run <code>python scripts/archive.py sign K000001</code>.", "You"))
    if n["image_citations"]:
        todo.append(("Check page images", f"{n['image_citations']} citations rest on machine-read text or an index. "
                     f"Looking at the image would complete the citation for {n['cited']['image']} claims.", "AI drafts, you confirm"))
    if n["disputed"]:
        todo.append(("Settle the disagreements", f"{n['disputed']} claims are marked as disputed.", "AI researches, you decide"))
    if n["questions"]:
        todo.append(("Work the open questions", f"{len(n['questions'])} are open. Each lists its next steps below.", "Anyone"))
    steps = [("Collect", "You", "Find a document and note where it came from", f"{n['files']} files, {n['sources']} sources", ""),
             ("Record", "AI", "Transcribe it and break it into claims", f"{n['claims']} claims", ""),
             ("Check", "Automatic", "Structure, links, quotes, privacy and checksums", "Passed for this build", ""),
             ("Sign", "You", "Read the evidence and accept or reject", f"{n['signed']} signed", "hot"),
             ("Update", "Automatic", "Rebuild this page and the reading copy", "On every merge", "")]
    lay = Path(root) / "narratives/family-tree.layout.yaml"
    layout = parse(lay.read_text(encoding="utf-8")) if lay.is_file() else {}
    parts = [(n["cited"]["complete"], "Complete", "c0"), (n["cited"]["image"], "Need only an image check", "c1"),
             (n["cited"]["more"], "Missing more", "c2")]
    log = sorted(data["research"].values(), key=lambda r: r["id"])[-6:][::-1]
    values = {
        "HEAD": headline(n), "PEOPLE": n["people"], "CLAIMS": n["claims"], "DATE": f"{datetime.date.today():%B} {datetime.date.today().day}, {datetime.date.today().year}",
        "FUNNEL": bar(n["claims"], "claims recorded", f"from {n['sources']} sources")
        + bar(n["cited"]["complete"], "have at least one complete citation", "the rest are missing a detail")
        + bar(n["drafted"], "covered by a drafted conclusion", f"{len(data['conclusion'])} conclusions")
        + bar(n["signed"], "signed by a person", "only these count as verified", "hot"),
        "TODO": "".join(f'<li><h3>{a}</h3><p>{b}</p><span class="who">{c}</span></li>' for a, b, c in todo),
        "FLOW": "".join(f'<li class="{h}"><small>{w}</small><h3>{a}</h3><p>{d}</p><b>{v}</b></li>' for a, w, d, v, h in steps),
        "LINE": ladder(data, layout),
        "SEG": "".join(f'<i class="{c}" style="flex:{v}" title="{t}: {v} claims"></i>' for v, t, c in parts if v),
        "LEG": "".join(f'<div><i class="{c}"></i><b>{v}</b> {t}</div>' for v, t, c in parts),
        "KV": "".join(f"<b>{v}</b><span>{t}</span>" for v, t in [
            (n["disputed"], "claims where sources disagree"), (len(n["questions"]), "open questions"),
            (len(n["hypotheses"]), "open hypotheses"), (len(data["research"]), "searches logged")]),
        "LOG": "".join(f'<li>{escape(r["date"])}: {escape(r["goal"])} <small>({r["result"].replace("_", " ")})</small></li>' for r in log),
        "KN": len(n["waiting"]), "KL": items(n["waiting"], "conclusion", "statement"),
        "QN": len(n["questions"]), "QL": items(n["questions"], "question", "question"),
        "HN": len(n["hypotheses"]), "HL": items(n["hypotheses"], "hypothesis", "statement")}
    text = (Path(__file__).parent / "dashboard.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m[1]]), text)
