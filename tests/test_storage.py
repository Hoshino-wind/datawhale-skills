"""Regression checks for concurrent writers and malformed plans, using disposable files."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "datawhale-learning-navigation" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import plan

ORIGINAL = (
    "# 学习计划\r\n\r\n保留周日笔记。\r\n"
    "<!-- datawhale-progress:v1\r\n"
    '{"planId":"storage-test","weeklyHours":4,"stages":[{"id":"C30","units":4,'
    '"completedUnits":0,"actualHours":null,"passed":false}],"weekTasks":[]}\r\n'
    "-->\r\n"
).encode("utf-8")
WEEKLY = ("--weekly", "8")
PROGRESS = ("--stage", "C30", "--completed", "2", "--hours", "10")


def save_cli(path, *flags):
    return subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "plan.py"), str(path), *flags, "--save"],
        cwd=path.parent, capture_output=True, encoding="utf-8", timeout=10,
    )


def nested_writer(path):
    """Exercise the window after the outer writer checked the old content, before replacement."""
    path = Path(path).resolve()
    text = ORIGINAL.decode("utf-8")
    initial = plan.read_plan(text)
    outer = plan.render(text, plan.revised(initial, weekly=8))
    inner = plan.render(text, plan.revised(initial, stage="C30", completed=2, hours=10))
    replace = plan.os.replace
    attempts = []

    def interleave(src, dst):
        if Path(dst).resolve() == path and not attempts:
            attempts.append("entered")
            try:
                plan.save(path, ORIGINAL, inner)
            except (ValueError, OSError):
                attempts.append("rejected")
        replace(src, dst)

    with patch.object(plan.os, "replace", interleave):
        plan.save(path, ORIGINAL, outer)
    print(json.dumps(attempts))


class Storage(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "plan.md"
        self.path.write_bytes(ORIGINAL)

    def test_unchanged_first_save_writes_nothing(self):
        result = save_cli(self.path, "--weekly", "4")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)["saved"])
        self.assertEqual(self.path.read_bytes(), ORIGINAL)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_preview_hash_detects_later_note_edit(self):
        preview = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "plan.py"), str(self.path), *WEEKLY],
            cwd=self.path.parent, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(preview.returncode, 0, preview.stderr)
        revision = json.loads(preview.stdout)["sourceSha256"]
        self.assertEqual(revision, hashlib.sha256(ORIGINAL).hexdigest())
        edited = ORIGINAL + "新增笔记。\r\n".encode()
        self.path.write_bytes(edited)
        stale = save_cli(self.path, *WEEKLY, "--expect-sha256", revision)
        self.assertNotEqual(stale.returncode, 0)
        self.assertEqual(self.path.read_bytes(), edited)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        current = save_cli(self.path, *WEEKLY, "--expect-sha256", hashlib.sha256(edited).hexdigest())
        self.assertEqual(current.returncode, 0, current.stderr)
        self.assertEqual(Path(json.loads(current.stdout)["backup"]).read_bytes(), edited)
        self.assertTrue(self.path.read_bytes().endswith("新增笔记。\r\n".encode()))
        self.assertEqual(plan.read_plan(self.path.read_text(encoding="utf-8"))["weeklyHours"], 8)

    def test_save_rejects_replacing_an_unrelated_plan(self):
        text = ORIGINAL.decode("utf-8")
        different = plan.read_plan(text)
        different["planId"] = "other-plan"
        with self.assertRaises(ValueError):
            plan.save(self.path, ORIGINAL, plan.render(text, different))
        self.assertEqual(self.path.read_bytes(), ORIGINAL)
        self.assertFalse(list(self.path.parent.glob("*.bak")))

    def test_read_only_file_in_writable_directory(self):
        self.path.chmod(0o444)
        try:
            mode = self.path.stat().st_mode
            result = save_cli(self.path, *WEEKLY)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.path.read_bytes(), ORIGINAL)
            self.assertEqual(self.path.stat().st_mode, mode)
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        finally:
            self.path.chmod(0o600)  # Windows needs a writable file for temporary directory cleanup.

    def test_duplicate_fields_rejected_before_save(self):
        for before, after in [
            ('"weeklyHours":4', '"weeklyHours":2,"weeklyHours":4'),
            ('"completedUnits":0', '"completedUnits":3,"completedUnits":0'),
            ('"completedUnits":0', r'"completedUnits":3,"completed\u0055nits":0'),
            ('"completedUnits":0', r'"completedUnits":2,"sample":{"units":1,"hours":2,"\u0068ours":4}'),
        ]:
            with self.subTest(after=after):
                raw = ORIGINAL.replace(before.encode(), after.encode())
                self.path.write_bytes(raw)
                result = save_cli(self.path, *WEEKLY)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.path.read_bytes(), raw)
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])
                with self.assertRaises(ValueError):
                    plan.read_plan(raw.decode("utf-8"))

    def test_parallel_cli_writers_never_lose_acknowledged_changes(self):
        def launch(flags):
            gate.wait(timeout=10)
            return save_cli(self.path, *flags)

        with ThreadPoolExecutor(max_workers=2) as pool:
            for n in range(5):
                with self.subTest(attempt=n):
                    self.path.write_bytes(ORIGINAL)
                    gate = Barrier(2)
                    results = list(pool.map(launch, [WEEKLY, PROGRESS]))
                    saved = [run.returncode == 0 for run in results]
                    self.assertTrue(any(saved), [run.stderr for run in results])
                    for run in results:
                        if run.returncode:
                            self.assertTrue(run.stderr)
                            self.assertNotIn("Traceback", run.stderr)
                        else:
                            result = json.loads(run.stdout)
                            self.assertTrue(result["saved"])
                            self.assertTrue(Path(result["backup"]).is_file())
                    data = plan.read_plan(self.path.read_text(encoding="utf-8"))
                    self.assertEqual(data["weeklyHours"], 8 if saved[0] else 4)
                    stage = data["stages"][0]
                    self.assertEqual(stage["completedUnits"], 2 if saved[1] else 0)
                    self.assertEqual(stage["actualHours"], 10 if saved[1] else None)

    def test_nested_save_is_rejected_without_deadlock(self):
        # Isolate a potential blocking lock so that a regression cannot hang the suite.
        check = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-c",
             "import sys; from test_storage import nested_writer; nested_writer(sys.argv[1])",
             str(self.path)],
            cwd=TESTS, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertEqual(json.loads(check.stdout), ["entered", "rejected"])
        self.assertEqual(plan.read_plan(self.path.read_text(encoding="utf-8"))["weeklyHours"], 8)
        self.assertEqual([p.read_bytes() for p in self.path.parent.glob("*.bak")], [ORIGINAL])

    def test_failed_replace_releases_lock_and_retry_preserves_backups(self):
        text = ORIGINAL.decode("utf-8")
        update = plan.render(text, plan.revised(plan.read_plan(text), weekly=8))
        with patch.object(plan.os, "replace", side_effect=OSError("simulated disk failure")):
            with self.assertRaises(OSError):
                plan.save(self.path, ORIGINAL, update)
        self.assertEqual(self.path.read_bytes(), ORIGINAL)
        previous = self.path.read_bytes()
        backups = {}
        for flags in (WEEKLY, PROGRESS):
            result = save_cli(self.path, *flags)
            self.assertEqual(result.returncode, 0, result.stderr)
            backup = Path(json.loads(result.stdout)["backup"])
            self.assertNotIn(backup, backups)
            backups[backup] = previous
            for path, expected in backups.items():
                self.assertEqual(path.read_bytes(), expected)
            previous = self.path.read_bytes()
        self.assertEqual(plan.read_plan(previous.decode("utf-8"))["weeklyHours"], 8)


if __name__ == "__main__":
    unittest.main()
