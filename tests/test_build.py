"""Check installation outputs from a clean temporary build, without editing user files."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "datawhale-learning-navigation"


def contents(directory):
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


class Distribution(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.dist = self.root / "dist"
        for source in (NAME, "tools", "evals"):
            shutil.copytree(ROOT / source, self.root / source, ignore=shutil.ignore_patterns("__pycache__"))

    def run_build(self, *options, success=True):
        result = subprocess.run([sys.executable, "tools/build.py", *options], cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_install_and_repeat(self):
        before = contents(self.root)
        self.run_build("--check")
        self.assertEqual(contents(self.root), before)
        self.run_build()
        expected = contents(self.dist)
        (self.root / NAME / "references/private.md").write_text("draft", encoding="utf-8")
        (self.dist / "stale").write_text("stale", encoding="utf-8")
        self.run_build()
        self.assertEqual(expected, contents(self.dist))
        with zipfile.ZipFile(self.dist / f"{NAME}.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertEqual({n: z.read(n) for n in z.namelist()}, contents(self.dist / "skills"))
            self.assertIn(f"{NAME}/scripts/plan.py", z.namelist())
            self.assertIn(f"{NAME}/scripts/roadmap.py", z.namelist())
            self.assertEqual(len(z.namelist()), 26)
            z.extractall(self.root / "unpacked")
        unpacked = self.root / "unpacked" / NAME
        md = (unpacked / "references/plan-template.md").read_text(encoding="utf-8")
        preview = self.root / "draft.md"
        preview.write_text(md, encoding="utf-8")
        subprocess.run([sys.executable, str(unpacked / "scripts/plan.py"), str(preview)],
                       check=True, capture_output=True)

        target = self.root / "map.html"
        subprocess.run([sys.executable, str(unpacked / "scripts/plan.py"), str(preview), "--map", str(target)],
                       check=True, capture_output=True)
        self.assertIn("C30", target.read_text(encoding="utf-8"))

    def test_single_agent(self):
        self.run_build()
        docs = contents(self.dist / "single-agent")
        cards = {Path(p).name for p in docs if p.startswith("knowledge/")}
        self.assertEqual(len(cards), 19)
        prompt = docs["prompt.md"].decode()
        self.assertEqual(set(re.findall(r"L01-[\w-]+\.md", prompt)), cards)
        for data in docs.values():
            text = data.decode()
            self.assertNotIn("scripts/plan.py", text)
            self.assertNotIn("local-only", text)
            self.assertNotIn("references/", text)
            self.assertTrue(set(re.findall(r"L01-[\w-]+\.md", text)) <= cards)
            for card in cards:
                self.assertNotRegex(text, r"(?<![\w-])" + re.escape(card[4:]))

    def test_missing_practice_cannot_ship(self):
        self.run_build()
        previous = contents(self.dist)
        path = self.root / NAME / "references/capability-map.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        rows = [line for line in lines if line.startswith("| C")]
        self.assertEqual(len(rows), 34)
        lines[lines.index(rows[-1])] = rows[-1].rsplit("|", 2)[0] + "| |"
        path.write_text("\n".join(lines), encoding="utf-8")
        self.run_build("--check", success=False)
        self.run_build(success=False)
        self.assertEqual(previous, contents(self.dist))

    def test_missing_script_cannot_ship(self):
        (self.root / NAME / "scripts/plan.py").unlink()
        self.run_build(success=False)
        self.assertFalse(self.dist.exists())


if __name__ == "__main__":
    unittest.main()
