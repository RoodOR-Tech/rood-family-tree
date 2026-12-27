"""Checks on the exports, using a small made-up archive in a temporary folder."""
import contextlib, io, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import archive

BY = {"by": "ai:test", "date": "2026-01-01"}


class Exports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, archive, "ROOT", archive.ROOT)
        archive.ROOT = Path(tmp.name)
        self.put("person", "P000001", label="Ann Example", living=False)
        self.put("person", "P000002", label="Ann <script>x</script>", living=False)
        self.put("person", "P000003", label="Ann Duplicate", living=False, superseded_by="P000001")
        self.put("person", "P000004", label="Secret Living", living=True)
        self.put("family", "F000001", label="Secret couple", partners=["P000001", "P000004"])
        self.put("source", "S000001", title="Town paper", type="newspaper", **{"class": "original"})
        self.put("citation", "T000001", source="S000001", locator="Page 1", artifacts=[], missing=[])
        self.put("event", "E000001", type="birth", label="Birth of Ann",
                 participants=[{"person": "P000003", "role": "principal"}])
        self.claim("C000001", "E000001", "date", "1850", date_edtf="1850")
        self.claim("C000002", "P000003", "occupation", "Weaver")

    def put(self, kind, i, **fields):
        d = archive.ROOT / "records" / archive.TYPES[kind][1]
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{i}.yaml").write_text(archive.yaml.safe_dump({"id": i, "recorded": BY, **fields}))

    def claim(self, i, subject, prop, value, **more):
        self.put("claim", i, subject=subject, property=prop, value=value, status="unverified", evidence=[
            {"citation": "T000001", "information": "secondary", "evidence": "direct"}], **more)

    def build(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(archive.build(True), [])
        return {p.name: p.read_bytes().decode("utf-8", "ignore") for p in (archive.ROOT / "build").iterdir()}

    def test_living_people_are_in_no_export(self):
        for name, text in self.build().items():
            self.assertNotIn("Secret", text, name)

    def test_tree_drawn_with_a_living_person_is_left_out(self):
        d = archive.ROOT / "narratives"
        d.mkdir()
        (d / "family-tree.svg").write_text("<svg/>")
        layout = d / "family-tree.layout.yaml"
        layout.write_text("people: {P000001: {row: 0, col: 0}}")
        self.assertIn('id="treeimg"', self.build()["family-archive.html"])
        layout.write_text("people: {P000004: {row: 0, col: 0}}")
        self.assertNotIn('id="treeimg"', self.build()["family-archive.html"])

    def test_merged_person_is_listed_once_with_all_facts(self):
        out = self.build()
        self.assertNotIn("0 @P000003@ INDI", out["archive.ged"])
        self.assertIn("2 DATE 1850", out["archive.ged"])
        self.assertNotIn('<article id="P000003"', out["family-archive.html"])
        self.assertIn("Ann Example,Occupation,Weaver", out["facts.csv"])

    def test_record_text_cannot_run_as_code(self):
        self.assertNotIn("<script>x", self.build()["family-archive.html"])

    def test_warnings(self):
        self.claim("C000003", "E000001", "date", "Unknown", date_edtf="XXXX")
        self.put("family", "F000002", label="Pair", partners=["P000001", "P000002"])
        warnings = " ".join(archive.validate()[2])
        self.assertIn("F000002: no 'exists' claim", warnings)
        self.assertNotIn("differing date", warnings)

    def test_new_id_skips_other_branches(self):
        def git(*a):
            return "refs/heads/x\n" if a[0] == "for-each-ref" else "records/claims/C000009.yaml\n"
        self.addCleanup(setattr, archive, "git", archive.git)
        archive.git = git
        with contextlib.redirect_stdout(io.StringIO()) as out:
            archive.new("claim")
        self.assertIn("C000010", out.getvalue())


if __name__ == "__main__":
    unittest.main()
