#!/usr/bin/env python3
"""Archive tool: status, find, show, new, sign, validate, guard, build. Records in records/ are authoritative;
everything in build/ is generated and disposable."""
import csv, datetime, hashlib, json, re, sqlite3, subprocess, sys
from collections import defaultdict
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

import views

ROOT = Path(__file__).resolve().parent.parent
TYPES = {  # type: (ID letter, folder)
    "person": ("P", "persons"), "family": ("F", "families"),
    "relationship": ("B", "relationships"), "event": ("E", "events"),
    "place": ("L", "places"), "source": ("S", "sources"),
    "citation": ("T", "citations"), "artifact": ("A", "artifacts"),
    "claim": ("C", "claims"), "hypothesis": ("H", "hypotheses"),
    "conclusion": ("K", "conclusions"), "question": ("Q", "questions"),
    "research": ("R", "research-log"),
}
REVIEWED = {"established", "probable", "disproven"}
SCHEMA = json.loads((ROOT / "schema/records.schema.json").read_text(encoding="utf-8"))
ID_RE = re.compile(r"[A-Z]\d{6}")


class Loader(yaml.SafeLoader):
    """SafeLoader that leaves dates as text and rejects duplicate keys."""

    def construct_mapping(self, node, deep=False):
        keys = [k.value for k, _ in node.value]
        if len(keys) != len(set(keys)):
            raise yaml.YAMLError(f"duplicate key at {node.start_mark}")
        return super().construct_mapping(node, deep)


Loader.yaml_implicit_resolvers = {
    k: [r for r in v if r[0] != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}


def parse(text):
    return yaml.load(text, Loader=Loader)


def load():
    data, errors = {t: {} for t in TYPES}, []
    folders = {f: t for t, (_, f) in TYPES.items()}
    for path in sorted((ROOT / "records").rglob("*")):
        if path.is_dir():
            continue
        rel, kind = path.relative_to(ROOT), folders.get(path.parent.name)
        if path.suffix != ".yaml" or not kind:
            errors.append(f"{rel}: unexpected file; records are records/<folder>/<ID>.yaml")
            continue
        try:
            rec = parse(path.read_text(encoding="utf-8"))
        except (yaml.YAMLError, UnicodeDecodeError) as e:
            errors.append(f"{rel}: unreadable: {e}")
            continue
        checker = Draft202012Validator({"$ref": f"#/$defs/{kind}", "$defs": SCHEMA["$defs"]})
        bad = [f"{rel}: {'/'.join(map(str, e.path)) or 'record'}: {e.message}"
               for e in checker.iter_errors(rec)]
        errors += bad
        if bad:
            continue
        if rec["id"] != path.stem:
            errors.append(f"{rel}: id {rec['id']} does not match the file name")
        data[kind][rec["id"]] = rec
    return data, errors


def refs(value):
    """IDs in reference fields. Free text is not scanned."""
    if isinstance(value, dict):
        for v in value.values():
            yield from refs(v)
    elif isinstance(value, list):
        for v in value:
            yield from refs(v)
    elif isinstance(value, str) and ID_RE.fullmatch(value):
        yield value


def persons_of(sid, data):
    """People a claim about this subject would describe."""
    if sid in data["family"]:
        return data["family"][sid]["partners"]
    if sid in data["relationship"]:
        return [data["relationship"][sid][k] for k in ("from", "to")]
    if sid in data["event"]:
        return [p["person"] for p in data["event"][sid]["participants"]]
    return [sid] if sid in data["person"] else []


def is_private(pid, data):
    return data["person"][pid]["living"] in (True, "unknown")


def validate():
    data, errors = load()
    warnings = []
    known = {i for recs in data.values() for i in recs}
    for recs in data.values():
        for i, rec in recs.items():
            for r in set(refs(rec)) - known:
                errors.append(f"{i}: refers to missing record {r}")
    if errors:  # later checks assume well-formed, linked records
        return data, errors, warnings

    values = defaultdict(list)
    for i, c in data["claim"].items():
        if c["property"] == "date" and "date_edtf" not in c:
            errors.append(f"{i}: date claims need date_edtf")
        if c["status"] in REVIEWED:
            if "review" not in c:
                errors.append(f"{i}: '{c['status']}' needs a human review block")
            k = data["conclusion"].get(c.get("conclusion"))
            if not k or "review" not in k or i not in k["claims"]:
                errors.append(f"{i}: '{c['status']}' needs a reviewed conclusion that lists it")
        if c["status"] == "established" and all(
                data["citation"][e["citation"]]["missing"] for e in c["evidence"]):
            errors.append(f"{i}: cannot be established on incomplete citations alone")
        for p in persons_of(c["subject"], data):
            if is_private(p, data):
                errors.append(f"{i}: describes {p}, who is or may be living")
        # XXXX means "unknown", so it cannot disagree with a real date.
        if c["property"] in ("date", "place") and c["status"] != "disproven" \
                and c.get("date_edtf") != "XXXX" and "superseded_by" not in c:
            values[c["subject"], c["property"]].append(c)
    for (sid, prop), cs in values.items():
        if len({c.get("date_edtf", c["value"]) for c in cs}) > 1 and \
                any(c["status"] != "disputed" for c in cs):
            warnings.append(f"{sid}: differing {prop} claims not marked disputed: "
                            + ", ".join(c["id"] for c in cs))
    for i, h in data["hypothesis"].items():
        if h["status"] != "open" and "review" not in h:
            errors.append(f"{i}: only a human can close a hypothesis")
    asserted = {c["subject"] for c in data["claim"].values() if c["property"] == "exists"}
    for kind in ("family", "relationship"):
        for i, rec in data[kind].items():
            if i not in asserted and "superseded_by" not in rec:
                warnings.append(f"{i}: no 'exists' claim, so nothing cites a source for it")
    for i, q in data["question"].items():
        if q["status"] == "answered" and not q.get("answered_by"):
            warnings.append(f"{i}: answered, but answered_by is empty")

    for i, a in data["artifact"].items():
        for key in ("digital_location", "transcription"):
            loc = a[key]
            if loc and loc.startswith(("media/", "transcriptions/")):
                f = ROOT / loc
                if not f.is_file():
                    errors.append(f"{i}: {loc} is missing")
                elif key == "digital_location" and \
                        hashlib.sha256(f.read_bytes()).hexdigest() != a["sha256"]:
                    errors.append(f"{i}: checksum mismatch, {loc} has changed")
    warnings += unmatched_quotes(data)
    used = {a["digital_location"] for a in data["artifact"].values()}
    for f in (ROOT / "media").rglob("*"):
        if f.is_file() and f.relative_to(ROOT).as_posix() not in used:
            errors.append(f"{f.relative_to(ROOT)}: no artifact record")
    return data, errors, warnings


def unmatched_quotes(data):
    """Quotes that are not in the transcription they cite. Letters and digits are compared,
    so line breaks and punctuation do not matter. '...' and ';' separate parts of a quote."""
    def plain(s):
        return re.sub(r"[\W_]+", "", s).casefold()
    out, texts = [], {}
    for a, rec in data["artifact"].items():
        f = ROOT / (rec["transcription"] or "")
        if f.is_file():
            texts[a] = plain(re.sub(r"-\n\s*", "", f.read_text(encoding="utf-8")))
    for i, c in data["claim"].items():
        for e in c["evidence"]:
            body = "".join(texts.get(a, "") for a in data["citation"][e["citation"]]["artifacts"])
            parts = re.split(r"\.\.\.|\u2026|;|\[[^\]]*\]", e.get("quote", ""))
            if body and not all(plain(x) in body for x in parts):
                out.append(f"{i}: quote not found in the transcription cited by {e['citation']}")
    return out


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def guard(base):
    """Compare with a base branch: protects originals, IDs and reviewed records."""
    errors, warnings = [], []
    base = git("merge-base", base, "HEAD").strip()
    for line in git("diff", "--name-status", "--no-renames", base, "--",
                    "media", "records", "transcriptions").splitlines():
        state, path = line.split("\t", 1)
        if state == "A":
            continue
        if path.startswith("media/"):
            errors.append(f"{path}: originals must not be changed or removed")
        elif path.startswith("transcriptions/"):
            if state == "D":
                errors.append(f"{path}: transcriptions must not be removed")
            else:
                warnings.append(f"{path}: transcription changed; check it against the image")
        elif state == "D":
            errors.append(f"{path}: records are never deleted; use superseded_by")
        else:
            old = parse(git("show", f"{base}:{path}"))
            new = parse((ROOT / path).read_text(encoding="utf-8"))
            if old.get("review") and old["review"] == new.get("review"):
                errors.append(f"{path}: reviewed record changed without a new human review")
            elif old.get("review") and not new.get("review"):
                errors.append(f"{path}: human review removed")
    return errors, warnings


def new(kind):
    letter, folder = TYPES[kind]
    d = ROOT / "records" / folder
    d.mkdir(parents=True, exist_ok=True)
    names = [p.stem for p in d.glob(f"{letter}*.yaml")]
    try:  # IDs on other fetched branches are taken too
        for ref in git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes").split():
            names += [Path(x).stem for x in
                      git("ls-tree", "-r", "--name-only", ref, "--", f"records/{folder}/").splitlines()]
    except (OSError, subprocess.CalledProcessError):
        print("note: could not check other branches for used IDs", file=sys.stderr)
    n = max([int(x[1:]) for x in names if ID_RE.fullmatch(x)] or [0]) + 1
    path = d / f"{letter}{n:06d}.yaml"
    spec = SCHEMA["$defs"][kind]
    rec = {k: ([] if spec["properties"][k].get("type") == "array" else None)
           for k in spec["required"]}
    rec["id"] = path.stem
    rec["recorded"] = {"by": None, "date": datetime.date.today().isoformat()}
    with path.open("x", encoding="utf-8") as f:
        yaml.safe_dump(rec, f, sort_keys=False, allow_unicode=True)
    print(path.relative_to(ROOT))


MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()


def ged_date(e):
    """EDTF to GEDCOM; None where GEDCOM cannot express it."""
    def one(x):
        m = re.fullmatch(r"(\d{4})(?:-(\d\d))?(?:-(\d\d))?([?~%]?)", x)
        if not m or (m[2] and not 1 <= int(m[2]) <= 12):
            return None
        s = " ".join(filter(None, [m[3] and str(int(m[3])), m[2] and MONTHS[int(m[2]) - 1], m[1]]))
        return s, bool(m[4])
    if "/" not in e:
        r = one(e)
        return r and ("ABT " if r[1] else "") + r[0]
    a, b = (None if x == ".." else one(x) for x in e.split("/"))
    if a and b:
        return f"BET {a[0]} AND {b[0]}"
    return f"AFT {a[0]}" if a else f"BEF {b[0]}" if b else None


def build(all_claims):
    data, errors, _ = validate()
    if errors:
        return errors
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    hidden = {p for p in data["person"] if is_private(p, data)}
    # Drop hidden people and every record that refers to them.
    public = {t: {i: r for i, r in recs.items() if not hidden & set(refs(r))}
              for t, recs in data.items()}

    db_path = out / "archive.sqlite"
    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    for kind, recs in public.items():
        cols = list(SCHEMA["$defs"][kind]["properties"])
        rows = [[json.dumps(r[c], ensure_ascii=False) if isinstance(r.get(c), (list, dict, bool))
                 else r.get(c) for c in cols] for r in recs.values()]
        db.execute(f'CREATE TABLE "{kind}" ({", ".join(chr(34) + c + chr(34) for c in cols)})')
        db.executemany(f'INSERT INTO "{kind}" VALUES ({",".join("?" * len(cols))})', rows)
        with (out / f"{kind}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
    db.execute("CREATE TABLE claim_evidence (claim, citation, information, evidence, quote)")
    db.executemany("INSERT INTO claim_evidence VALUES (?,?,?,?,?)", [
        (i, e["citation"], e["information"], e["evidence"], e.get("quote"))
        for i, c in public["claim"].items() for e in c["evidence"]])
    db.commit()
    db.close()

    import report
    r = report.Report(public, ROOT, hidden, parse)
    (out / "family-archive.html").write_text(r.html(), encoding="utf-8")
    import dashboard
    (out / "dashboard.html").write_text(dashboard.page(public, ROOT, parse), encoding="utf-8")
    with (out / "facts.csv").open("w", newline="", encoding="utf-8-sig") as f:
        r.facts_csv(f)

    # GEDCOM has no notion of a merged record: point at the current one, and list it once.
    def now(i):
        return views.current(i, public)

    def live(kind):
        return {i: r for i, r in public[kind].items() if "superseded_by" not in r}

    # GEDCOM carries reviewed facts only, unless --all is given.
    ok = {"established", "probable"} | ({"possible", "unverified", "disputed"} if all_claims else set())
    claims = defaultdict(list)
    for c in public["claim"].values():
        if c["status"] in ok and "superseded_by" not in c:
            claims[now(c["subject"]), c["property"]].append(c)

    def clean(s):
        return " ".join(str(s).split()).replace("@", "@@")

    def fact(lines, tag, eid):
        lines.append(f"1 {tag}")
        for prop, sub in (("date", "DATE"), ("place", "PLAC")):
            for c in claims[eid, prop]:
                v = ged_date(c["date_edtf"]) if prop == "date" else clean(c["value"])
                if v:
                    lines.append(f"2 {sub} {v}")
                    break
        for c in claims[eid, "date"] + claims[eid, "place"]:
            lines.append(f"2 NOTE {c['id']} [{c['status']}] {clean(c['value'])}")

    g = ["0 HEAD", "1 SOUR FAMILY_ARCHIVE", "1 GEDC", "2 VERS 5.5.1", "2 FORM LINEAGE-LINKED",
         "1 CHAR UTF-8", "1 SUBM @U1@", "0 @U1@ SUBM", "1 NAME Family Archive"]
    fams = []
    kids = defaultdict(set)
    for b, r in live("relationship").items():
        if r["type"] == "parent_child" and claims[b, "exists"]:
            kids[now(r["to"])].add(now(r["from"]))
    links = defaultdict(list)
    for f, fam in live("family").items():
        if not claims[f, "exists"]:
            continue
        partners = [now(p) for p in fam["partners"]]
        lines = [f"0 @{f}@ FAM", "1 NOTE Partners' sex is not asserted; HUSB/WIFE order is only a GEDCOM slot"]
        for tag, p in zip(("HUSB", "WIFE"), partners):
            lines.append(f"1 {tag} @{p}@")
            links[p].append(f"1 FAMS @{f}@")
        for child, parents in kids.items():
            if set(partners) <= parents:
                lines.append(f"1 CHIL @{child}@")
                links[child].append(f"1 FAMC @{f}@")
        fams += lines
    for p in live("person"):
        names, facts = claims[p, "name"], []
        for e, ev in live("event").items():
            tag = {"birth": "BIRT", "death": "DEAT", "burial": "BURI"}.get(ev["type"])
            if tag and any(now(x["person"]) == p and x["role"] == "principal" for x in ev["participants"]) \
                    and (claims[e, "date"] or claims[e, "place"]):
                fact(facts, tag, e)
        if not (names or facts or links[p]):
            continue
        g.append(f"0 @{p}@ INDI")
        g += [f"1 NAME {clean(c['value'])}" for c in names] or \
             [f"1 NAME {clean(public['person'][p]['label'])}"]
        g += facts
        g += links[p]
    (out / "archive.ged").write_text("\n".join(g + fams + ["0 TRLR"]) + "\n", encoding="utf-8")
    print(f"Built {out.relative_to(ROOT)}/ ({len(hidden)} private people left out)")
    return []


def unmerged():
    """Branches with work that is not on main yet."""
    try:
        refs_ = git("for-each-ref", "--no-merged=origin/main", "--sort=-committerdate",
                    "--format=%(refname:short) %(committerdate:short)", "refs/remotes", "refs/heads")
    except (OSError, subprocess.CalledProcessError):
        return ["  could not check; run git fetch"]
    return [f"  {x}" for x in refs_.splitlines()]


def sign(i, ask=input):
    """A person approves a conclusion or closes a hypothesis. Agents must not run this."""
    data, errors, _ = validate()
    if errors:
        return errors
    kind = {"K": "conclusion", "H": "hypothesis"}.get(i[:1])
    rec = data.get(kind, {}).get(i)
    if not rec:
        return [f"{i}: give the ID of a conclusion (K) or hypothesis (H)"]
    if "review" in rec:
        return [f"{i}: already signed by {rec['review']['by'][6:]}"]
    print(yaml.safe_dump({k: v for k, v in rec.items() if k not in ("recorded", "claims")},
                         sort_keys=False, allow_unicode=True, width=95))
    for c in rec.get("claims", []):
        print(f"{c} {views.summary(c, data)}")
        for e in data["claim"][c]["evidence"]:
            t = data["citation"][e["citation"]]
            files = [data["artifact"][a]["digital_location"] for a in t["artifacts"]]
            print(f"   {views.summary(e['citation'], data)}\n   \"{e.get('quote', 'no quote')}\"")
            print(f"   image: {', '.join(files) or 'none stored'}; missing: {'; '.join(t['missing']) or 'nothing'}")
    choices = ("probable", "established", "disproven") if kind == "conclusion" else ("supported", "rejected")
    status_ = ask(f"\nYour decision ({', '.join(choices)}), or Enter to stop: ").strip().lower()
    if status_ not in choices:
        return ["nothing was signed"]
    name = ask("Your full name: ").strip()
    if not name or ask("Have you read the evidence yourself, not only this summary? (yes/no): ").strip().lower() != "yes":
        return ["nothing was signed"]
    block = f"review:\n  by: {json.dumps('human:' + name, ensure_ascii=False)}\n  date: '{datetime.date.today()}'\n"
    before = {}
    for j in [i] + rec.get("claims", []):
        k = "claim" if j[0] == "C" else kind
        path = ROOT / "records" / TYPES[k][1] / f"{j}.yaml"
        old = before[path] = path.read_text(encoding="utf-8")
        text = old
        if k != "conclusion":
            text = re.sub(r"(?m)^status: .*$", f"status: {status_}", text, count=1)
        if k == "claim":
            text = re.sub(r"(?m)^conclusion: .*\n", "", text).rstrip("\n") + f"\nconclusion: {i}"
        path.write_text(text.rstrip("\n") + "\n" + block, encoding="utf-8")
    errors = validate()[1]
    if errors:
        for path, old in before.items():
            path.write_text(old, encoding="utf-8")
        return errors + ["nothing was signed"]
    print(f"Signed {i}" + (f" and {len(before) - 1} claims" if len(before) > 1 else "")
          + ". Commit the change and open a pull request.")
    return []


def look(a):
    """status, find and show: read-only, and usable even while some records are broken."""
    data, errors = load()
    for e in errors:
        print("ERROR", e, file=sys.stderr)
    if a[0] == "status":
        print(views.status(data))
        waiting = unmerged()
        print(f"\nBRANCHES NOT YET ON MAIN ({len(waiting)}) Read these before starting new research.")
        print("\n".join(waiting))
    elif a[0] == "show":
        for i in a[1:]:
            text = views.show(i.upper(), data, refs, lambda r: yaml.safe_dump(
                r, sort_keys=False, allow_unicode=True, width=100))
            print(text or f"{i}: no such record")
    else:
        notes = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8")
                 for p in sorted((ROOT / "transcriptions").glob("*.txt"))}
        hits, near = views.find(" ".join(a[1:]).split(), data, notes)
        print("\n".join(hits) or "Nothing found." + (f" Similar words: {', '.join(near)}" if near else ""))


def main(a):
    if a == ["status"] or len(a) > 1 and a[0] in ("find", "show"):
        return look(a)
    if len(a) == 2 and a[0] == "new" and a[1] in TYPES:
        return new(a[1])
    if a == ["summary"]:
        import dashboard
        return print(dashboard.summary(load()[0]))
    warnings = []
    if a == ["validate"]:
        data, errors, warnings = validate()
        print(", ".join(f"{len(v)} {k}" for k, v in data.items() if v))
    elif len(a) == 2 and a[0] == "sign":
        if not sys.stdin.isatty():
            sys.exit("sign needs a person at a keyboard")
        errors = sign(a[1].upper())
    elif len(a) == 2 and a[0] == "guard":
        errors, warnings = guard(a[1])
    elif a in (["build"], ["build", "--all"]):
        errors = build("--all" in a)
    else:
        sys.exit("usage: archive.py status | find <words> | show <ID>... | new <type> | validate |\n"
                 "                  sign <K or H ID> | guard <base> | summary | build [--all]\n"
                 "types: " + ", ".join(TYPES))
    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR", e)
    if errors:
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main(sys.argv[1:])
