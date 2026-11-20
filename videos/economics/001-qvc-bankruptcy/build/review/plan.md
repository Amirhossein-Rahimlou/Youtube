# Review gates: plan - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| G9 | Topic has high potential | demand 15/30, subtotal 65 | high_potential in research/topics/<slug>/data.json (median top-10 >= 300k, >= 3 small-channel wins) | warn |
| G0 | Lessons from published videos applied | report 0 d old, 0 lessons, 0 unanswered | learn.json <= 14 days old; every lesson id answered in lessons.md | pass |
| G1a | Median shot length | 3.24 s | <= 4.0 s | pass |
| G1b | No over-long shot | 3 too long | photo/clip <= 6.5 s, data and 3D <= 9 s | FAIL |
| G1c | No flash-frame shots | 1 under 0.9 s | >= 0.9 s | FAIL |
| G1d | Hook density (first 30 s) | 11 shots | >= 9 shots in 0:00-0:30 | pass |
| G1e | First visual change | 2.6 s | <= 3.0 s | pass |
| G2a | Distinct shot types | 13 | >= 9 | pass |
| G2b | No graphic type 3x in a row | 0 runs | 0 | pass |
| G2c | No type dominates | clip 25% | <= 35% of runtime | pass |
| G2d | Transition mix | 72% hard cuts | 50-88% cuts, rest motivated transitions | pass |
| G3a | Every shot states what it shows | 0 missing | 0 | pass |
| G3b | Every photo/clip/logo has a match level | 0 missing | exact|related|generic | pass |
| G3c | Generic stock share | 1% | <= 15% of runtime | pass |
| G3d | Subject-specific visuals | 71% | >= 65% (real subject or our sourced data) | pass |
| G3e | Generic only for footage | 0 | 0 | pass |
| G4a | Every asset licensed for commercial use | 0 problems | 0 | pass |
| G4b | Sound licenses | 0 problems | 0 | pass |
| G4c | Credits file for the description | present | build/credits.md | pass |
| G4d | Voice licensed for monetization | gemini gemini-2.5-flash-preview-tts: commercial | commercial (Kokoro, or a paid ElevenLabs plan) | pass |
| G5 | Every on-screen fact is sourced | 0 unsourced | 0 | pass |
| G6a | SFX density | 12.3/min | 8-32 per minute | pass |
| G6e | SFX are short, never looped or stacked | 0 too long, 0 stacked | <= 1.5 s each (risers 2.5 s), no repeats within 0.3 s | pass |
| G6b | Music changes with the story | 8 cues | >= 4 cues (> 6 min) | pass |
| G6c | Music drops before reveals | 8 | >= 3 | pass |
| G6d | Chapter breaks | 6 | >= 3 | pass |
| G8 | Target length 10-16 min | 8.9 min | 10-16 min (script 1,500-2,400 words) | warn |
| G7 | Design system lint | 0 issues | 0 | pass |
| G11a | Every song is licensed, serious, and fits its mood | 0 bad | 0 (no playful or comic songs) | pass |
| G11b | Opening song is new | unanswered-questions | never opened another video | pass |
| G11e | No song runs too long | longest cue 91 s | <= 150 s | pass |
| G11f | Next cue changes the song | 1 cues in a row on one song | 1 | pass |

## Forced revisions (all must be fixed, then re-run)

- [G9] Pick another topic or angle and run Research (mode topic) again
- [G1b] s073 (line) holds 9.4 s: split it or add a second visual
- [G1b] s090 (number) holds 7.0 s: split it or add a second visual
- [G1b] s094 (kinetic) holds 6.9 s: split it or add a second visual
- [G1c] s003 is 0.90 s
- [G8] Lengthen the script: add a beat to the unravel or the aftermath, not padding
