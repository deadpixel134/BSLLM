"""Section access works for both editions without disclosing unrelated text."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


class SectionAccess(unittest.TestCase):
    def test_both_editions(self):
        for lang in ("ko", "en"):
            root = Path(__file__).resolve().parents[1] / lang / "beat-saber-mapping"
            spec = importlib.util.spec_from_file_location("picker", root / "scripts/read_section.py")
            picker = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(picker)
            lines = (root / "references/checks.md").read_text(encoding="utf-8").splitlines()
            self.assertEqual(picker.select("checks:10-14").splitlines()[1:], lines[9:14])
            for invalid in ("../SKILL", "checks:0", "checks:9-2", "checks:100000", "checks:abc"):
                with self.assertRaises(ValueError):
                    picker.select(invalid)
            with TemporaryDirectory() as tmp:
                sample = Path(tmp) / "cues.md"
                sample.write_text("# Main\n## Start\n~~~\n## hidden\n~~~\n## End\nPrivate text", encoding="utf-8")
                self.assertEqual(picker.select("cues", sample.parent).splitlines()[1:],
                                 ["2-5 Start", "6-7 End"])
