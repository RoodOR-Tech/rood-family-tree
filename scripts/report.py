"""Builds the reading copy: one HTML file that opens in any browser, offline, with the
people, facts, evidence, documents and open questions in plain language."""
import base64, csv, datetime, io, re
from html import escape
from pathlib import Path

import views as V

ID = re.compile(r"\b[A-Z]\d{6}\b")
MAX_WIDTH = 1800  # pixels; the full-size file stays in media/


def picture(path):
    """Reduced copies of an image or PDF as data URIs. Originals are only read."""
    from PIL import Image
    if path.suffix.lower() == ".pdf":
        import pypdfium2
        doc = pypdfium2.PdfDocument(path)
        pages = [p.render(scale=MAX_WIDTH / p.get_width()).to_pil() for p in doc]
    elif path.suffix.lower() in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".gif"):
        pages = [Image.open(path)]
    else:
        return []
    out = []
    for im in pages:
        if im.mode in ("P", "RGBA", "LA"):
            im = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
        im = im.convert("RGB")
        if im.width > MAX_WIDTH:
            im = im.resize((MAX_WIDTH, round(im.height * MAX_WIDTH / im.width)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=60)
        out.append("data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode())
    return out


def first_upper(s):
    return s[:1].upper() + s[1:]


class Report:
    def __init__(self, data, root, hidden, parse):
        self.d, self.root, self.hidden, self.parse = data, root, hidden, parse
        self.ix = V.Index(data)
        self.pages = {p for p in self.ix.people()} | set(data["artifact"]) | set(data["source"]) \
            | set(data["question"]) | set(data["hypothesis"]) | set(data["conclusion"])

    # small pieces
    def link(self, i, text=None, cls=""):
        i = V.current(i, self.d)
        text = escape(text or V.summary(i, self.d))
        return f'<a href="#{i}" class="{cls}">{text}</a>' if i in self.pages else text

    def text(self, s):
        """Escaped text, with record numbers turned into links."""
        return ID.sub(lambda m: self.link(m[0], m[0], "id"), escape(str(s)))

    def badge(self, status):
        return f'<span class="badge {status}">{V.STATUS[status]}</span>'

    def items(self, xs):
        return "<ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul>" if xs else ""

    def evidence(self, c):
        out = []
        for e in c["evidence"]:
            t = self.d["citation"].get(e["citation"])
            if not t:
                continue
            s = f'<p>{self.link(t["source"], self.source_title(t["source"]))}. {self.text(t["locator"])}.'
            for a in t["artifacts"]:
                if a in self.d["artifact"]:
                    s += f' {self.link(a, "See the document")}.'
            if e.get("quote"):
                s += f'<q>{escape(e["quote"])}</q>'
            if e["evidence"] == "indirect":
                s += "<small>Inferred: the source does not say this outright.</small>"
            if t["missing"]:
                s += f'<small>Still missing: {escape("; ".join(t["missing"]))}</small>'
            out.append(s + "</p>")
        if c.get("reasoning"):
            out.append(f'<p>Reasoning: {self.text(c["reasoning"])}</p>')
        if c.get("notes"):
            out.append(f'<p>Note: {self.text(c["notes"])}</p>')
        if c.get("review"):
            out.append(f'<p>Reviewed by {escape(c["review"]["by"][6:])}, {escape(c["review"]["date"])}.</p>')
        return "".join(out) + f'<small>Record {c["id"]}</small>'

    def source_title(self, s):
        return self.d["source"][s]["title"] if s in self.d["source"] else "Source not included"

    def page(self, i, title, body, kind, extra=""):
        return (f'<article id="{i}" data-kind="{kind}" data-title="{escape(title)}">'
                f'<h2>{escape(title)}</h2>{extra}{body}<p class="recno">Record {i}</p></article>')

    # pages
    def person(self, p):
        r, body = self.d["person"][p], ""
        groups = {}
        for how, q, link in self.ix.kin[p]:
            groups.setdefault(how, {}).setdefault(q, []).append(link)
        fam = ""
        for how in ("Parents", "Married or partnered with", "Children", "Brothers and sisters",
                    "Other connections"):
            rows = []
            for q, links in groups.get(how, {}).items():
                cs = [c for l in links for c in self.ix.claims[l]]
                note = "".join(f" <details><summary>{self.badge(c['status'])} why?</summary>"
                               f"<p>{self.text(c['value'])}</p>{self.evidence(c)}</details>" for c in cs) \
                    or ' <span class="badge none">No source recorded</span>'
                life = self.ix.life(q)
                rows.append(self.link(q) + (f" <small>{escape(life)}</small>" if life else "") + note)
            if rows:
                fam += f"<h4>{how}</h4>{self.items(rows)}"
        if fam:
            body += f'<h3>Family</h3><div class="family">{fam}</div>'
        rows = "".join(
            f'<div class="fact"><div class="what">{escape(label)}</div><div><details><summary>'
            f'<span class="val">{escape(c["value"])}</span> {self.badge(c["status"])}</summary>'
            f'{self.evidence(c)}</details></div></div>' for label, c in self.ix.facts(p))
        body += f"<h3>Facts</h3><p class=hint>Tap a fact to see where it comes from.</p>{rows}" if rows \
            else "<h3>Facts</h3><p>Nothing recorded yet beyond the family links.</p>"
        bare = [self.d["event"][e]["label"] for e, _ in self.ix.events[p] if not self.ix.claims[e]]
        if bare:
            body += "<h4>Also recorded, details not yet known</h4>" + self.items(map(escape, bare))
        ids = {p, *self.ix.merged[p]}
        docs = [a for a, x in self.d["artifact"].items() if ids & set(x["persons"])]
        body += self.section("Documents", docs)
        for title, kind in (("Conclusions", "conclusion"), ("Open theories", "hypothesis"),
                            ("Questions", "question")):
            hit = [i for i, x in self.d[kind].items() if x.get("status", "open") != "rejected" and (
                ids & set(x.get("about", [])) or kind == "conclusion" and ids & set(ID.findall(x["statement"])))]
            body += self.section(title, hit)
        if r.get("notes"):
            body += f'<h3>Notes</h3><p>{self.text(r["notes"])}</p>'
        if self.ix.merged[p]:
            old = "; ".join(f'{self.d["person"][m]["label"]} ({m})' for m in self.ix.merged[p])
            body += f"<p>Earlier records combined into this one: {escape(old)}</p>"
        life = self.ix.life(p)
        return self.page(p, r["label"], body, "Person", f'<p class="life">{escape(first_upper(life))}</p>' if life else "")

    def section(self, title, ids):
        return f"<h3>{title}</h3>" + self.items(self.link(i, self.plain(i)) for i in ids) if ids else ""

    def plain(self, i):
        r = V.record(i, self.d)
        s = r.get("title") or r.get("statement") or r.get("question") or V.summary(i, self.d)
        return re.sub(r"\s*\([A-Z]\d{6}(, [A-Z]\d{6})*\)", "", s)

    def document(self, a):
        r, body = self.d["artifact"][a], ""
        path = self.root / (r["digital_location"] or "")
        pics = picture(path) if path.is_file() else []
        when = V.words(r["date_edtf"])
        body += f'<p>{escape(r["description"])}</p><p>Date: {escape(when or "unknown")}. {self.text(r.get("date_note", ""))}</p>'
        if r["persons"]:
            body += "<h3>People in it</h3>" + self.items(self.link(p) for p in r["persons"] if p in self.d["person"])
        body += "".join(f'<button class="pic"><img loading="lazy" src="{u}" alt="{escape(r["title"])}"></button>' for u in pics)
        if path.is_file():
            body += f'<p><small>{"Tap the picture to enlarge it. This is a reduced copy. " if pics else "Cannot be shown here. "}The original file is {escape(r["digital_location"])} in the archive.</small></p>'
        tr = self.root / (r["transcription"] or "")
        if tr.is_file():
            body += f'<h3>What it says</h3><pre>{escape(tr.read_text(encoding="utf-8"))}</pre>'
        for k, name in (("acquisition", "Where it came from"), ("digitization", "About the copy"), ("rights", "Rights"), ("notes", "Notes")):
            if r.get(k):
                body += f"<p>{name}: {self.text(r[k])}</p>"
        return self.page(a, r["title"], body, "Document")

    def source(self, s):
        r = self.d["source"][s]
        lines = [r["type"].replace("_", " ").capitalize()] + [r.get(k) for k in ("creator", "publication", "repository")]
        body = f'<p>{". ".join(escape(x.rstrip(".")) for x in lines if x)}.</p>'
        if re.match(r"https?://", r.get("url") or ""):
            body += f'<p><a href="{escape(r["url"])}" rel="noreferrer" target="_blank">Open the source online</a></p>'
        if r.get("notes"):
            body += f'<p>{self.text(r["notes"])}</p>'
        cites = {t for t, x in self.d["citation"].items() if x["source"] == s}
        body += self.section("Documents", sorted({a for t in cites for a in self.d["citation"][t]["artifacts"] if a in self.d["artifact"]}))
        used = []
        for p in self.ix.people():
            used += [f'{self.link(p)}: {escape(label)}, {escape(c["value"])}' for label, c in self.ix.facts(p)
                     if cites & {e["citation"] for e in c["evidence"]}]
        if used:
            body += "<h3>Facts taken from it</h3>" + self.items(dict.fromkeys(used))
        return self.page(s, r["title"], body, "Source")

    def question(self, q):
        r = self.d["question"][q]
        body = f'<p><span class="badge">{r["status"].capitalize()}</span></p>'
        body += self.section("Answered by", [k for k in r.get("answered_by", []) if k in self.d["conclusion"]])
        body += "<h3>Next steps</h3>" + self.items(map(self.text, r["next_steps"])) if r["next_steps"] else ""
        return self.page(q, self.plain(q), body + (f'<p>{self.text(r["notes"])}</p>' if r.get("notes") else ""), "Question")

    def theory(self, h):
        r, state = self.d["hypothesis"][h], {"open": "Open", "supported": "Supported", "rejected": "Rejected"}
        body = f'<p><span class="badge">{state[r["status"]]}</span></p>'
        for k, name in (("for", "Points for it"), ("against", "Points against it"), ("test", "What would settle it")):
            if r[k]:
                body += f"<h3>{name}</h3>" + self.items(map(self.text, r[k]))
        return self.page(h, self.plain(h), body + (f'<h3>Notes</h3><p>{self.text(r["notes"])}</p>' if r.get("notes") else ""), "Theory")

    def signed(self, k):
        rv = self.d["conclusion"][k].get("review")
        return f'Signed by {rv["by"][6:]}, {rv["date"]}' if rv else "Draft: not yet signed by a person"

    def conclusion(self, k):
        r = self.d["conclusion"][k]
        body = f'<p><span class="badge {"probable" if "review" in r else "unverified"}">{escape(self.signed(k))}</span></p>'
        for key, name in (("reasoning", "Why"), ("conflicts", "What does not fit"), ("research_scope", "What was and was not checked"), ("notes", "Notes")):
            if r.get(key):
                body += f"<h3>{name}</h3><p>{self.text(r[key])}</p>"
        return self.page(k, self.plain(k), body, "Conclusion")

    def listing(self, ids, note=lambda i: ""):
        return '<ul class="list">' + "".join(
            f"<li>{self.link(i, self.plain(i))}<small>{escape(note(i))}</small></li>" for i in ids) + "</ul>"

    def timeline(self):
        rows = []
        for e, ev in self.d["event"].items():
            for c in self.ix.claims[e]:
                if c["property"] == "date" and c["status"] != "disproven" and V.year(c.get("date_edtf")):
                    who = [x["person"] for x in ev["participants"] if x["person"] in self.d["person"]]
                    label = self.link(who[0], ev["label"]) if who else escape(ev["label"])
                    rows.append((V.date_key(c["date_edtf"]), e, f'<div class="fact"><div class="what">{escape(first_upper(V.words(c["date_edtf"]) or c["value"]))}'
                                 f'</div><div>{label} {self.badge(c["status"])}</div></div>'))
        out, last = "", None
        for key, _, html in sorted(rows):
            if key[:2] != last:
                last = key[:2]
                out += f"<h3>{last}00s</h3>"
            out += html
        return out

    def tree(self):
        svg, lay = self.root / "narratives/family-tree.svg", self.root / "narratives/family-tree.layout.yaml"
        if not svg.is_file() or not lay.is_file():
            return ""
        if self.hidden & set(self.parse(lay.read_text(encoding="utf-8")).get("people", {})):
            return ""  # drawn before someone was marked as living
        uri = "data:image/svg+xml;base64," + base64.b64encode(svg.read_bytes()).decode()
        return f'<p><button data-zoom="1.25">Larger</button> <button data-zoom="0.8">Smaller</button></p><div class="scroll"><img id="treeimg" src="{uri}" alt="Family tree"></div>'

    def html(self):
        d, people = self.d, self.ix.people()
        people.sort(key=lambda p: d["person"][p]["label"].casefold())
        tree = self.tree()
        counts = {s: sum(c["status"] == s for c in d["claim"].values()) for s in V.STATUS}
        meaning = {
            "established": "Proven to a high standard and signed by a person.",
            "probable": "The evidence clearly favours it. Signed by a person.",
            "possible": "There is some evidence, but other answers are still open.",
            "unverified": "Copied from a source. Nobody has weighed it yet.",
            "disputed": "Sources give different answers. Every version is kept.",
            "disproven": "Shown to be wrong. Kept so nobody repeats it."}
        legend = "".join(f'<div class="fact"><div>{self.badge(s)}</div><div>{meaning[s]} <small>{counts[s]} facts</small></div></div>' for s in V.STATUS)
        open_q = [q for q, r in d["question"].items() if r["status"] == "open"]
        shut_q = [q for q, r in d["question"].items() if r["status"] != "open"]
        docs = sorted(d["artifact"], key=lambda a: V.date_key(d["artifact"][a]["date_edtf"]))
        srcs = sorted(d["source"], key=lambda s: d["source"][s]["title"].casefold())
        start = "<h2>Rood Family Archive</h2>" \
            f"<p>What we know about the family, and how we know it: {len(people)} people, {len(d['claim'])} facts, {len(docs)} documents and {len(srcs)} sources. " \
            "Pick a person to see their family and facts. Tap any fact to see the source behind it.</p>"
        if d["conclusion"]:
            start += "<h3>Main findings</h3>" + self.listing(d["conclusion"], self.signed)
        start += f"<h3>How sure are we?</h3><p>Every fact carries one of these labels.</p>{legend}"
        if open_q:
            start += "<h3>Still to find out</h3>" + self.listing(open_q)
        start += "<h3>Before you share this</h3><p>This is a private family copy. Living people are left out. Some clippings are still in copyright, so please do not post it online.</p>"
        log = "".join(f'<li>{escape(r["date"])}: {escape(r["goal"])}<small>{self.text(r["summary"])}</small></li>' for r in d["research"].values())
        tabs = [("start", "Start", start),
                ("people", "People", "<h2>People</h2>" + self.listing(people, self.ix.life)),
                ("tree", "Family tree", tree and "<h2>Family tree</h2>" + tree),
                ("timeline", "Timeline", "<h2>Timeline</h2><p>Events with a known date. Where sources disagree, each date is listed.</p>" + self.timeline()),
                ("documents", "Documents", "<h2>Documents</h2>" + self.listing(docs, lambda a: V.words(d["artifact"][a]["date_edtf"]) or "Date unknown")),
                ("sources", "Sources", "<h2>Sources</h2>" + self.listing(srcs)),
                ("questions", "Open questions", "<h2>Open questions</h2>" + self.listing(open_q)
                 + "<h3>Theories being tested</h3>" + self.listing([h for h, r in d["hypothesis"].items() if r["status"] == "open"])
                 + ("<h3>Closed questions</h3>" + self.listing(shut_q, lambda q: d["question"][q]["status"].capitalize()) if shut_q else "")
                 + f'<h3>Searches already made</h3><ul class="list">{log}</ul>')]
        tabs = [t for t in tabs if t[2]]
        body = "".join(f'<section id="{i}">{h}</section>' for i, _, h in tabs)
        for ids, make in ((people, self.person), (docs, self.document), (srcs, self.source), (d["question"], self.question),
                          (d["hypothesis"], self.theory), (d["conclusion"], self.conclusion)):
            body += "".join(map(make, ids))
        nav = "".join(f'<a href="#{i}">{n}</a>' for i, n, _ in tabs)
        page = (Path(__file__).parent / "report.html").read_text(encoding="utf-8")
        parts = {"NAV": nav, "BODY": body, "DATE": datetime.date.today().isoformat()}
        return re.sub(r"\{\{(\w+)\}\}", lambda m: parts[m[1]], page)

    def facts_csv(self, f):
        w = csv.writer(f)
        w.writerow(["Person", "Fact", "Value", "Sort date", "How sure", "Source", "Exact words", "Person ID", "Claim ID"])
        for p in self.ix.people():
            for label, c in self.ix.facts(p):
                ts = [self.d["citation"][e["citation"]] for e in c["evidence"] if e["citation"] in self.d["citation"]]
                w.writerow([self.d["person"][p]["label"], label, c["value"], c.get("date_edtf", ""), V.STATUS[c["status"]],
                            "; ".join(f'{self.source_title(t["source"])}, {t["locator"]}' for t in ts),
                            " | ".join(e["quote"] for e in c["evidence"] if e.get("quote")), p, c["id"]])
