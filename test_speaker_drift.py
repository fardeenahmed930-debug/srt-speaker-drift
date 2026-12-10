from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from speaker_drift import Segment, audit, read_cues, read_timeline

ROOT = Path(__file__).resolve().parent


class AuditTests(unittest.TestCase):
    def test_demo_reports_three_different_issues(self):
        findings = list(audit(read_cues(ROOT / "sample.srt"),
                              read_timeline(ROOT / "timeline.csv"), 250))
        self.assertEqual([(r["cue"], r["issue"]) for r in findings], [
            (1, "speaker_mismatch"), (2, "boundary_drift"), (3, "ambiguous_reference"),
        ])
        self.assertEqual(findings[1]["start_delta_ms"], 400)
        self.assertEqual(findings[1]["end_delta_ms"], 100)
        self.assertEqual([c["overlap_ms"] for c in findings[2]["candidates"]], [400, 400])

    def test_touching_intervals_are_not_overlapping(self):
        timeline = [Segment(0, 1000, "A"), Segment(1000, 2000, "B")]
        self.assertEqual(list(audit([(1, Segment(1000, 2000, "B"))], timeline, 0)), [])

    def test_tolerance_is_inclusive(self):
        self.assertEqual(list(audit([(1, Segment(1250, 2000, "A"))],
                                    [Segment(1000, 2250, "A")], 250)), [])

    def test_missing_label_and_missing_reference(self):
        self.assertEqual([r["issue"] for r in audit(
            [(1, Segment(0, 100, "")), (2, Segment(200, 300, "A"))],
            [Segment(0, 100, "A")], 0,
        )], ["missing_speaker_label", "no_reference_overlap"])

    def test_reference_overlap_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "timeline.csv"
            path.write_text("start_ms,end_ms,speaker\n0,100,A\n50,150,B\n")
            with self.assertRaisesRegex(ValueError, "must not overlap"):
                read_timeline(path)

    def test_malformed_srt_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "broken.srt"
            path.write_text("1\n00:00:61,000 --> 00:01:02,000\n[A] Hello")
            with self.assertRaisesRegex(ValueError, "invalid timestamps"):
                list(read_cues(path))
