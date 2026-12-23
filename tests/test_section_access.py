"""Section access works for both editions without disclosing unrelated text."""
import importlib.util
import inspect
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest

EDITIONS = [Path(__file__).resolve().parents[1] / lang / "beat-saber-mapping" for lang in ("ko", "en")]


def load(root, name):
    spec = importlib.util.spec_from_file_location(f"{root.parent.name}_{name}", root / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.pop("read_section", None)  # Each edition reads its own references.
    sys.path.insert(0, str(root / "scripts"))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


class SectionAccess(unittest.TestCase):
    def test_both_editions(self):
        for root in EDITIONS:
            picker = load(root, "read_section")
            lines = (root / "references/checks.md").read_text(encoding="utf-8").splitlines()
            self.assertEqual(picker.select("checks:10-14").splitlines()[1:], lines[9:14])
            for invalid in ("../SKILL", "checks:0", "checks:9-2", "checks:100000", "checks:abc", "checks#missing",
                            "references/../SKILL.md#x", ""):
                with self.assertRaises(ValueError):
                    picker.select(invalid)
            with TemporaryDirectory() as tmp:
                sample = Path(tmp) / "cues.md"
                sample.write_text("# Main\n## Start\n~~~\n## hidden\n~~~\n## End\nPrivate text", encoding="utf-8")
                self.assertEqual(picker.select("cues", sample.parent).splitlines()[1:],
                                 ["2-5 Start", "6-7 End"])
                with self.assertRaises(ValueError):
                    picker.select("cues#hidden", sample.parent)

    def test_anchor_includes_subsections_and_stops_at_the_next_peer(self):
        picker = load(EDITIONS[0], "read_section")
        with TemporaryDirectory() as tmp:
            sample = Path(tmp) / "cues.md"
            sample.write_text("# M\n## 1. 첫 `절`, 시작\na\n### 하위\nb\n## 끝\nc", encoding="utf-8")
            for form in ("cues#1-첫-절-시작", "references/cues.md#1-첫-절-시작"):
                self.assertEqual(picker.select(form, sample.parent).splitlines()[0], "cues:2-5")
            both = picker.collect(["cues#1-첫-절-시작", "cues#하위", "cues#끝"], sample.parent)
            self.assertEqual(both.count("### 하위"), 1)
            self.assertIn("## 끝", both)

    def test_long_output_names_everything_left(self):
        picker = load(EDITIONS[0], "read_section")
        with TemporaryDirectory() as tmp:
            sample = Path(tmp) / "cues.md"
            body = [f"줄 {i} " + "가" * 20 for i in range(60)]
            sample.write_text("\n".join(["# M", "## A", *body, "## B", *body, "## C", "end"]), encoding="utf-8")
            queries, seen = ["cues#a", "cues#b", "cues#c"], []
            for _ in range(20):
                out = picker.collect(queries, sample.parent, limit=1500)
                self.assertLessEqual(len(out.encode()), 1500 + 400)
                *text, last = out.split("\n")
                more = last.startswith("NOT SHOWN YET")
                seen += [l for l in (text if more else out.split("\n")) if not re.match(r"cues:[0-9]", l)]
                if not more:
                    break
                queries = last.split('read_section.py" ')[1].split()
            self.assertEqual(seen, sample.read_text(encoding="utf-8").split("\n")[1:])

    def test_a_cut_in_the_middle_is_noticed(self):
        for root in EDITIONS:
            picker, progress = load(root, "read_section"), load(root, "mapping_progress")
            self.assertEqual(picker.notice("short"), "short")
            for text in ("가" * 3000, "가" * 3000 + "\nNOT SHOWN YET. Run next: x"):
                lines = picker.notice(text).split("\n")
                self.assertGreaterEqual(int(re.search(r"[0-9]+", lines[0])[0]), len(text.encode()) / 2)
                self.assertTrue(any("truncated" in line for line in lines[-2:]))
                self.assertEqual("NOT SHOWN" in text, lines[-1].startswith("NOT SHOWN YET"))
                self.assertIn(text.split("\n")[0], lines)
            for role, step in (("main", 1), ("chart", 2), ("chart", 3), ("stage", 2), ("stage", 4), ("main", 5)):
                guide = progress.step_guide(role, step)
                shown = picker.notice(picker.collect(guide["read"].split('read_section.py" ')[1].split()))
                self.assertNotIn("NOT SHOWN YET", shown)
                self.assertGreaterEqual(guide["outputTokens"], len(shown.encode()) // 2 - 200)

    def test_every_guide_link_opens(self):
        for root in EDITIONS:
            picker = load(root, "read_section")
            for page in [root / "SKILL.md", *(root / "references").glob("*.md")]:
                text = page.read_text(encoding="utf-8")
                for name, anchor in re.findall(r"\]\((?:references/)?([\w-]*)(?:\.md)?#([^)]+)\)", text):
                    if name in ("", "SKILL"):
                        name = page.stem if not name else "SKILL"
                    if name == "SKILL":
                        continue
                    with self.subTest(page=page.name, link=f"{name}#{anchor}"):
                        picker.select(f"{name}#{anchor}")

    def test_function_table_matches_the_tools(self):
        for root in EDITIONS:
            table = (root / "references/stage-tools.md").read_text(encoding="utf-8")
            cues = load(root, "stage_cues")
            calls = dict(Clock=cues.Clock, **{n: getattr(cues.Stage, n) for n in
                         ("light", "spin", "shape", "ribbon", "prefab", "surface", "layer", "requirements", "merge")})
            for name, call in calls.items():
                params = list(inspect.signature(call).parameters.values())
                if name != "Clock":
                    params = params[1:]
                shown = str(inspect.Signature(params)).replace("'", '"')
                self.assertIn(f"`{name}{shown}`", table, root.parent.name)
