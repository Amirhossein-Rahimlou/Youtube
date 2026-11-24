# Review gates: render - PASS

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| R1 | Format | 1920x1080 30/1 | 1920x1080 30fps | pass |
| R2 | Length (mid-roll ads) | 11.2 min | >= 8:00 | pass |
| R3 | No frozen picture | 0 freezes | none >= 1.6 s | pass |
| R4 | No black gaps | 0 | 0 | pass |
| R5a | Loudness | -14.2 LUFS | -14 +/- 1 LUFS | pass |
| R5b | True peak | -1.9 dBTP | <= -1 dBTP | pass |
| R6 | No dead air | 0 gaps | none >= 1.2 s (except planned drops) | pass |
| R7 | Measured visual change rate | 14.4/min | >= 12 per minute | pass |
| R8a | Music sits under the voice (median) | 24.7 LU below the voice | >= 18 LU | pass |
| R8b | Music never crowds a word | 16.1 LU (5th percentile) | >= 10 LU | pass |
| R8c | Music in pauses stays below the voice level | loudest -27.2 LUFS vs voice -16.9 | <= voice - 3 LU | pass |
| R8d | Music follows the story (bed calm, hook and peak lift) | bed -42.7, build -39.5, hook -35.2, outro -41.1, peak -36.1 LUFS | peak >= bed + 3 LU, hook >= bed + 2 LU | pass |
| R9 | Music listening review (Gemini) | Gemini unavailable: HTTP Error 404: Not Found | scores >= 8 | warn |

## Forced revisions (all must be fixed, then re-run)

- [R9] Listen to the four clips in build/review/music-*.mp3 yourself
