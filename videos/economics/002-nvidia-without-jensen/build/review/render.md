# Review gates: render - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| R1 | Format | 1920x1080 30/1 | 1920x1080 30fps | pass |
| R2 | Length (mid-roll ads) | 11.0 min | >= 8:00 | pass |
| R3 | No frozen picture | 0 freezes | none >= 1.6 s | pass |
| R4 | No black gaps | 1 | 0 | FAIL |
| R5a | Loudness | -14.3 LUFS | -14 +/- 1 LUFS | pass |
| R5b | True peak | -0.8 dBTP | <= -1 dBTP | FAIL |
| R6 | No dead air | 0 gaps | none >= 1.2 s (except planned drops) | pass |
| R7 | Measured visual change rate | 16.4/min | >= 12 per minute | pass |

## Forced revisions (all must be fixed, then re-run)

- [R4] black 128.1-128.7 s
- [R5b] True peak: -0.8 dBTP (target <= -1 dBTP)
