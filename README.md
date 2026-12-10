# SRT Speaker Drift

Audit speaker-labeled subtitles against a timestamped reference timeline. The CLI reports speaker mismatches, boundary drift, and cues that span multiple reference segments.

## Run the demo

Requires Python 3.10 or later. There are no runtime dependencies.

```bash
python speaker_drift.py sample.srt timeline.csv
```

| Cue | Finding | Explanation |
| --- | --- | --- |
| 1 | `speaker_mismatch` | The cue says Bob and the reference says Alice. |
| 2 | `boundary_drift` | The cue starts 400 ms late and ends 100 ms late. |
| 3 | `ambiguous_reference` | The cue overlaps Alice and Bob for 400 ms each. |
| 4 | No finding | The cue matches the reference. |

The demo exits with status 1 because it contains findings. Exit code 0 means clean and 2 means invalid input or an I/O error.

## Comparison rules

Use UTF-8 SRT with numeric cue IDs, standard timestamps, and case-sensitive `[Speaker]` labels at the start of the first text line. The reference CSV uses `start_ms,end_ms,speaker`. It accepts unsorted intervals and rejects overlapping ones. Adjacent intervals are allowed.

Cues that overlap multiple reference segments are reported as ambiguous, even when one overlap is larger. This leaves multi-segment decisions to the reviewer. For cues with a single reference segment, the CLI compares the labels and computes signed start and end differences relative to that segment. A difference is flagged only when its magnitude exceeds `--tolerance-ms` (250 ms by default).

Boundary drift assumes comparable cue and reference granularity. If a reference interval contains several subtitle-sized phrases, some valid cues may have different boundaries. The tool compares supplied annotations and does not infer speakers from audio.

```bash
python -m unittest -v
```
