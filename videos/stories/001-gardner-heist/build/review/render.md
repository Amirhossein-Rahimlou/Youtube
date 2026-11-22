# Review gates: render - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| R1 | Format | 1920x1080 30/1 | 1920x1080 30fps | pass |
| R2 | Length (mid-roll ads) | 11.8 min | >= 8:00 | pass |
| R3 | No frozen picture | 1 freezes | none >= 1.6 s | FAIL |
| R4 | No black gaps | 2 | 0 | FAIL |
| R5a | Loudness | -14.0 LUFS | -14 +/- 1 LUFS | pass |
| R5b | True peak | -1.4 dBTP | <= -1 dBTP | pass |
| R6 | No dead air | 0 gaps | none >= 1.2 s (except planned drops) | pass |
| R7 | Measured visual change rate | 13.1/min | >= 12 per minute | pass |
| R8a | Music sits under the voice (median) | 22.2 LU below the voice | >= 18 LU | pass |
| R8b | Music never crowds a word | 13.3 LU (5th percentile) | >= 10 LU | pass |
| R8c | Music in pauses stays below the voice level | loudest -27.2 LUFS vs voice -17.2 | <= voice - 3 LU | pass |
| R8d | Music follows the story (bed calm, hook and peak lift) | bed -44.1, build -40.6, hook -35.6, outro -37.8, peak -37.0 LUFS | peak >= bed + 3 LU, hook >= bed + 2 LU | pass |
| R9 | Music listening review (Gemini) | Gemini unavailable: HTTP Error 404: Not Found | scores >= 8 | warn |

## Forced revisions (all must be fixed, then re-run)

- [R3] static frame 2.9-6.1 s: add motion
- [R4] black 2.9-6.1 s
- [R4] black 186.2-187.2 s
- [R9] Listen to the four clips in build/review/music-*.mp3 yourself
