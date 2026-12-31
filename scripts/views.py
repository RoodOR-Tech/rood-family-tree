"""Read-only views of the records, shared by the command line and the reading copy.
Functions take the `data` dictionary from archive.load(); nothing here writes files."""
import difflib, re
from collections import defaultdict

STATUS = {  # claim status in plain words
    "established": "Established", "probable": "Probable", "possible": "Possible",
    "unverified": "Not yet checked", "disputed": "Sources disagree", "disproven": "Disproven"}
MONTHS = ("January February March April May June July August September October November "
          "December").split()


def current(i, data):
    """Follow superseded_by to the record now in use."""
    seen = set()
    while i not in seen:
        seen.add(i)
        i = next((r[i].get("superseded_by", i) for r in data.values() if i in r), i)
    return i


def record(i, data):
    return next((r[i] for r in data.values() if i in r), None)


def summary(i, data):
    """One line that says what a record is."""
    r = record(i, data)
    if not r:
        return "(not available)"
    if "property" in r:
        about = summary(r["subject"], data)
        return f"{about}: {r['property']} = {r['value']} [{r['status']}]"
    if "locator" in r:
        return f"{summary(r['source'], data)}, {r['locator']}"
    if "goal" in r:
        return f"{r['date']} {r['goal']} [{r['result']}]"
    text = next((r[k] for k in ("label", "title", "statement", "question", "name", "description")
                 if r.get(k)), None) or f"{r['type']}: {summary(r['from'], data)} to {summary(r['to'], data)}"
    if "status" in r:
        text += f" [{r['status']}]"
    return text


def year(edtf):
    """First year named, for sorting. None when unknown."""
    m = re.search(r"\d[\dX]{3}", edtf or "")
    return int(m[0].replace("X", "0")) if m else None


def date_key(edtf):
    m = re.search(r"\d[\dX]{3}(-\d\d)?(-\d\d)?", edtf or "")
    return m[0].replace("X", "0") if m else "9999"


def words(edtf):
    """EDTF in plain words, or None when unknown or not simple."""
    if not edtf or year(edtf) is None:
        return None
    if "/" in edtf:
        a, b = edtf.split("/")
        if a == "..":
            return f"by {words(b)}"
        return f"after {words(a)}" if b == ".." else f"between {words(a)} and {words(b)}"
    if edtf[-1] in "?~%":
        return "about " + words(edtf[:-1])
    if "X" in edtf:
        return edtf[:3] + "0s" if re.fullmatch(r"\d{3}X", edtf) else None
    p = edtf.split("-")
    if len(p) > 1 and not 1 <= int(p[1]) <= 12:
        return None
    return p[0] if len(p) == 1 else " ".join(
        filter(None, [MONTHS[int(p[1]) - 1], f"{int(p[2])}," if len(p) == 3 else "", p[0]]))


class Index:
    """Looks up everything known about a person, following merged records."""

    def __init__(self, data):
        self.data = data
        self.merged, self.claims = defaultdict(list), defaultdict(list)
        self.events, self.kin = defaultdict(list), defaultdict(list)
        for p, r in data["person"].items():
            if "superseded_by" in r:
                self.merged[current(p, data)].append(p)
        for c in data["claim"].values():
            if "superseded_by" not in c:
                self.claims[c["subject"]].append(c)
        for e, r in data["event"].items():
            if "superseded_by" not in r:
                for x in r["participants"]:
                    self.events[current(x["person"], data)].append((e, x["role"]))
        for f, r in data["family"].items():
            if "superseded_by" not in r:
                ps = [current(p, data) for p in r["partners"]]
                for p in ps:
                    for q in ps:
                        if p != q:
                            self.kin[p].append(("Married or partnered with", q, f))
        ways = {"parent_child": ("Children", "Parents"), "sibling": ("Brothers and sisters",) * 2}
        for b, r in data["relationship"].items():
            if "superseded_by" not in r:
                one, two = ways.get(r["type"], ("Other connections",) * 2)
                x, y = current(r["from"], data), current(r["to"], data)
                self.kin[x].append((one, y, b))
                self.kin[y].append((two, x, b))

    def people(self):
        return [p for p, r in self.data["person"].items() if "superseded_by" not in r]

    def facts(self, pid):
        """(label, claim) pairs: the person's own claims, then those about their events."""
        out = []
        for p in [pid] + self.merged[pid]:
            out += [(c["property"].replace("_", " ").capitalize(), c) for c in self.claims[p]]
        order = {"birth": 0, "marriage": 1, "death": 3, "burial": 4}
        for e, role in sorted(self.events[pid],
                              key=lambda x: order.get(self.data["event"][x[0]]["type"], 2)):
            ev = self.data["event"][e]
            name = ev["type"].capitalize() if ev["type"] in order else ev["label"]
            if role not in ("principal", "spouse"):
                name += f" ({role})"
            out += [(f"{name}: {c['property'].replace('_', ' ')}", c) for c in self.claims[e]]
        return out

    def life(self, pid):
        """'born ... died ...' using the most exact dates. A ? marks a disagreement."""
        out = []
        for kind, word in (("birth", "born"), ("death", "died")):
            cs = [c for e, role in self.events[pid] if role == "principal"
                  and self.data["event"][e]["type"] == kind
                  for c in self.claims[e] if c["property"] == "date"
                  and c["status"] != "disproven" and words(c.get("date_edtf"))]
            if kind == "birth" and not cs:
                cs = [c for p in [pid] + self.merged[pid] for c in self.claims[p]
                      if c["property"] == "birth_estimate" and c["status"] != "disproven"
                      and words(c.get("date_edtf"))]
            if cs:
                best = max(cs, key=lambda c: ("/" not in c["date_edtf"], len(c["date_edtf"].rstrip("?~%")),
                                              len(c["evidence"])))
                out.append(f"{word} {words(best['date_edtf'])}"
                           + (" (?)" if best["status"] == "disputed" else ""))
        return ", ".join(out)


def related(i, data, refs):
    return [j for recs in data.values() for j, r in recs.items() if j != i and i in set(refs(r))]


def show(i, data, refs, dump):
    """Everything about one record, in one screenful where possible."""
    r = record(i, data)
    if not r:
        return None
    out = [dump({k: v for k, v in r.items() if k != "recorded" and v not in (None, [])}).rstrip()]
    done = {i}
    if i in data["person"]:
        ix, pid = Index(data), current(i, data)
        if pid != i:
            out.append(f"\nMERGED: now {pid} {summary(pid, data)}. Facts below are for {pid}.")
        out.append(f"\nFACTS ({ix.life(pid) or 'no birth or death date'})")
        for label, c in ix.facts(pid):
            cites = ", ".join(dict.fromkeys(e["citation"] for e in c["evidence"]))
            out.append(f"  {c['id']} {label} = {c['value']} [{c['status']}] {cites}")
            done |= {c["id"], c["subject"]}
        out.append("\nFAMILY")
        for how, q, link in ix.kin[pid]:
            cs = ix.claims[link]
            out.append(f"  {link} {how}: {q} {data['person'][q]['label']} "
                       + (", ".join(f"{c['id']} [{c['status']}]" for c in cs) or "[NO CLAIM]"))
            done |= {link} | {c["id"] for c in cs}
    links = [j for j in dict.fromkeys(refs(r)) if j != i]
    if links:
        out.append("\nREFERS TO")
        out += [f"  {j} {summary(j, data)}" for j in links]
    back = [j for j in related(i, data, refs) if j not in done]
    if back:
        out.append("\nREFERRED TO BY")
        out += [f"  {j} {summary(j, data)}" for j in back]
    return "\n".join(out)


def text_of(value):
    if isinstance(value, dict):
        return " ".join(text_of(v) for k, v in value.items() if k != "recorded")
    if isinstance(value, list):
        return " ".join(map(text_of, value))
    return "" if value is None else " ".join(str(value).split())


def find(terms, data, transcripts):
    """Records and transcriptions containing every word. Case is ignored."""
    terms = [t.casefold() for t in terms]
    texts = {i: text_of(r) for recs in data.values() for i, r in recs.items()}
    texts |= {name: " ".join(t.split()) for name, t in transcripts.items()}
    hits = []
    for i, t in texts.items():
        low = t.casefold()
        if all(x in low for x in terms):
            at = low.find(terms[0])
            line = summary(i, data) if record(i, data) else "transcription"
            if not all(x in line.casefold() for x in terms):
                line += f"  ...{t[max(0, at - 50):at + 90]}..."
            hits.append(f"{i} {line}")
    if not hits:
        vocab = {w for t in texts.values() for w in re.findall(r"\w{3,}", t.casefold())}
        near = [w for x in terms for w in difflib.get_close_matches(x, vocab, 5, 0.75)]
        return [], near
    return hits, []


def status(data):
    """What is unfinished: the first thing to read when starting work."""
    def section(title, ids):
        return [f"\n{title} ({len(ids)})"] + [f"  {i} {summary(i, data)}" for i in ids]
    out = ["CLAIMS " + ", ".join(
        f"{n} {s}" for s in STATUS if (n := sum(c["status"] == s for c in data["claim"].values())))]
    out += section("CONCLUSIONS WAITING FOR A HUMAN SIGNATURE",
                   [i for i, k in data["conclusion"].items() if "review" not in k and "superseded_by" not in k])
    out += section("DISPUTED CLAIMS", [i for i, c in data["claim"].items() if c["status"] == "disputed"])
    out += section("OPEN QUESTIONS", [i for i, q in data["question"].items() if q["status"] == "open"])
    out += section("OPEN HYPOTHESES", [i for i, h in data["hypothesis"].items() if h["status"] == "open"])
    return "\n".join(out)
