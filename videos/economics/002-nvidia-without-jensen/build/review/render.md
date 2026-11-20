# Review gates: render - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| R1 | Format | 1920x1080 30/1 | 1920x1080 30fps | pass |
| R2 | Length (mid-roll ads) | 11.0 min | >= 8:00 | pass |
| R3 | No frozen picture | 0 freezes | none >= 1.6 s | pass |
| R4 | No black gaps | 0 | 0 | pass |
| R5a | Loudness | -15.5 LUFS | -14 +/- 1 LUFS | FAIL |
| R5b | True peak | -2.7 dBTP | <= -1 dBTP | pass |
| R6 | No dead air | 0 gaps | none >= 1.2 s (except planned drops) | pass |
| R7 | Measured visual change rate | 16.3/min | >= 12 per minute | pass |

## Forced revisions (all must be fixed, then re-run)

- [R5a] Loudness: -15.5 LUFS (target -14 +/- 1 LUFS)
