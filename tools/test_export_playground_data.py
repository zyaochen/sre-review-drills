"""Unit tests for tools/export_playground_data.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import export_playground_data


class TestExportPlaygroundData(unittest.TestCase):
    def test_bundle_has_50_drills_and_10_anti_patterns(self) -> None:
        bundle = export_playground_data.build_bundle()
        self.assertEqual(len(bundle["questions"]), 50)
        self.assertEqual(len(bundle["anti_patterns"]), 10)
        for stage in range(1, 6):
            stage_qs = [q for q in bundle["questions"] if q["stage"] == stage]
            self.assertEqual(len(stage_qs), 10)
        for q in bundle["questions"]:
            self.assertTrue(q["title"])
            self.assertTrue(q["brief"])
            self.assertTrue(q["rubric"]["pass"])
            self.assertTrue(q["rubric"]["strong"])
            self.assertTrue(q["rubric"]["staff"])

    def test_committed_json_is_in_sync(self) -> None:
        self.assertEqual(export_playground_data.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
