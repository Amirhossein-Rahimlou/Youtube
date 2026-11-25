# Review gates: render - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| SR1 | Vertical format | 1080x1920 30/1 | 1080x1920 30fps | pass |
| SR2 | Counts as a Short | 41.8 s | <= 3:00 (vertical) | pass |
| SR3 | No frozen picture | 0 freezes | none >= 1.0 s | pass |
| SR4 | No black frames (the first frame is the cover in the feed) | 0 | 0 | pass |
| SR5a | Loudness | -14.0 LUFS | -14 +/- 1 LUFS | pass |
| SR5b | True peak | -1.4 dBTP | <= -1 dBTP | pass |
| SR6 | No dead air | 0 gaps | none >= 0.6 s | pass |
| SR7 | Measured visual change rate | 41/min | >= 25 per minute | pass |
| R8a | Music sits under the voice (median) | 19.7 LU below the voice | >= 18 LU | pass |
| R8b | Music never crowds a word | 12.2 LU (5th percentile) | >= 10 LU | pass |
| R8c | Music in pauses stays below the voice level | loudest -31.2 LUFS vs voice -19.0 | <= voice - 3 LU | pass |
| R8d | Music follows the story (bed calm, hook and peak lift) | hook -37.3, peak -39.9 LUFS | peak >= bed + 3 LU, hook >= bed + 2 LU | FAIL |
| R10a | Effects never cover a word | 6.0 LU under the voice (5th percentile), closest 2.9 LU | >= 6 LU (5th pct), never closer than 3 LU | FAIL |
| R10b | Effects are audible | median effect -27.3 LUFS vs voice -19.0 | >= voice - 22 LU | pass |

## Forced revisions (all must be fixed, then re-run)

- [R8d] Check the cue roles in music.json and the LEVEL table in prepare_film.mjs
- [R10a] Lower SFX_LU in prepare_film.mjs for the loud ids, or move the effect into a pause
