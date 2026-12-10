"""Audit labeled SRT cues against a reference speaker timeline."""
import argparse
from bisect import bisect_right
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import re

STAMP = r"(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})"
TIMING = re.compile(rf"({STAMP})\s+-->\s+({STAMP})")
SPEAKER = re.compile(r"\[([^\[\]\n]+)\]")


@dataclass(frozen=True)
class Segment:
    start: int
    end: int
    speaker: str


def milliseconds(value):
    match = re.fullmatch(STAMP, value)
    if not match:
        raise ValueError(f"Invalid timestamp: {value!r}")
    h, m, s, ms = map(int, match.groups())
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def read_cues(path):
    contents = Path(path).read_text(encoding="utf-8-sig").strip()
    seen = set()
    for block in re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", contents) if contents else []:
        lines = block.splitlines()
        if len(lines) < 3 or not re.fullmatch(r"[0-9]+", lines[0].strip()):
            raise ValueError("Expected a numbered SRT cue with timestamp and text")
        identifier = int(lines[0])
        timing = TIMING.fullmatch(lines[1].strip())
        if not timing or identifier in seen:
            raise ValueError(f"Cue {identifier}: invalid timestamps or duplicate ID")
        start, end = map(milliseconds, (timing[1], timing[6]))
        if start >= end:
            raise ValueError(f"Cue {identifier}: start must precede end")
        seen.add(identifier)
        label = SPEAKER.match(lines[2].lstrip())
        yield identifier, Segment(start, end, label[1].strip() if label else "")


def read_timeline(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["start_ms", "end_ms", "speaker"]:
            raise ValueError("Timeline header must be start_ms,end_ms,speaker")
        segments = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Timeline line {reader.line_num}: expected three cells")
            start, end = int(row["start_ms"]), int(row["end_ms"])
            label = row["speaker"].strip()
            if start < 0 or start >= end or not label:
                raise ValueError(f"Timeline line {reader.line_num}: invalid interval or speaker")
            segments.append(Segment(start, end, label))
    segments.sort(key=lambda segment: segment.start)
    if any(left.end > right.start for left, right in zip(segments, segments[1:])):
        raise ValueError("Reference timeline intervals must not overlap")
    return segments


def audit(cues, timeline, tolerance_ms):
    ends = [segment.end for segment in timeline]
    for identifier, cue in cues:
        candidates = []
        index = bisect_right(ends, cue.start)
        while index < len(timeline) and timeline[index].start < cue.end:
            segment = timeline[index]
            overlap = min(cue.end, segment.end) - max(cue.start, segment.start)
            candidates.append({"speaker": segment.speaker, "overlap_ms": overlap})
            index += 1
        finding = {"cue": identifier, "cue_speaker": cue.speaker or None}
        if not candidates:
            yield {**finding, "issue": "no_reference_overlap"}
            continue
        if len(candidates) > 1:
            yield {**finding, "issue": "ambiguous_reference", "candidates": candidates}
            continue
        reference = timeline[index - 1]
        matching = {**finding, "reference_speaker": reference.speaker,
                    "overlap_ms": candidates[0]["overlap_ms"]}
        if not cue.speaker:
            yield {**matching, "issue": "missing_speaker_label"}
        elif cue.speaker != reference.speaker:
            yield {**matching, "issue": "speaker_mismatch"}
        start_delta, end_delta = cue.start - reference.start, cue.end - reference.end
        if max(abs(start_delta), abs(end_delta)) > tolerance_ms:
            yield {**matching, "issue": "boundary_drift", "start_delta_ms": start_delta,
                   "end_delta_ms": end_delta}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subtitles")
    parser.add_argument("timeline")
    parser.add_argument("--tolerance-ms", type=int, default=250)
    args = parser.parse_args(argv)
    if args.tolerance_ms < 0:
        parser.error("--tolerance-ms must be nonnegative")
    try:
        findings = list(audit(read_cues(args.subtitles), read_timeline(args.timeline),
                              args.tolerance_ms))
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"error: {error}\n")
    print(json.dumps({"findings": findings}, indent=2))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
