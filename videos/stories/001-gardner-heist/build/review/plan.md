# Review gates: plan - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| G9 | Topic has high potential | demand 30/30, subtotal 77 | high_potential in research/topics/<slug>/data.json (median top-10 >= 300k, >= 3 small-channel wins) | pass |
| G0 | Lessons from published videos applied | report 4 d old, 0 lessons, 0 unanswered | learn.json <= 14 days old; every lesson id answered in lessons.md | pass |
| G1a | Median shot length | 3.50 s | <= 4.0 s | pass |
| G1b | No over-long shot | 0 too long | photo/clip <= 6.5 s, data and 3D <= 9 s | pass |
| G1c | No flash-frame shots | 0 under 0.9 s | >= 0.9 s | pass |
| G1d | Hook density (first 30 s) | 13 shots | >= 9 shots in 0:00-0:30 | pass |
| G1e | First visual change | 2.9 s | <= 3.0 s | pass |
| G2a | Distinct shot types | 10 | >= 9 | pass |
| G2b | No graphic type 3x in a row | 0 runs | 0 | pass |
| G2c | No type dominates | photo 28% | <= 35% of runtime | pass |
| G2d | Transition mix | 74% hard cuts | 50-88% cuts, rest motivated transitions | pass |
| G3a | Every shot states what it shows | 0 missing | 0 | pass |
| G3b | Every photo/clip/logo has a match level | 0 missing | exact|related|generic | pass |
| G3c | Generic stock share | 1% | <= 15% of runtime | pass |
| G3d | Subject-specific visuals | 84% | >= 65% (real subject or our sourced data) | pass |
| G3e | Generic only for footage | 0 | 0 | pass |
| G3f | No footage repeated within 3 minutes | 0 repeats | 0 | pass |
| G4a | Every asset licensed for commercial use | 0 problems | 0 | pass |
| G4b | Sound licenses | 0 problems | 0 | pass |
| G4c | Credits file for the description | present | build/credits.md | pass |
| G4d | Voice licensed for monetization | gemini gemini-2.5-flash-preview-tts: commercial | commercial (Kokoro, or a paid ElevenLabs plan) | pass |
| G5 | Every on-screen fact is sourced | 0 unsourced | 0 | pass |
| G6a | SFX density | 12.6/min | 8-32 per minute | pass |
| G6e | SFX are short, never looped or stacked | 0 too long, 0 stacked | <= 1.5 s each (risers 2.5 s), no repeats within 0.3 s | pass |
| G6b | Music changes with the story | 9 cues | >= 4 cues (> 6 min) | pass |
| G6c | Music drops before reveals | 15 | >= 3 | pass |
| G6d | Chapter breaks | 9 | >= 3 | pass |
| G8 | Target length 10-16 min | 11.8 min | 10-16 min (script 1,500-2,400 words) | pass |
| G7 | Design system lint | 1 issues | 0 | FAIL |
| G11a | Every song is licensed, serious, and fits its mood | 0 bad | 0 (no playful or comic songs) | pass |
| G11b | Opening song is new | crypto | never opened another video | pass |
| G11e | No song runs too long | longest cue 123 s | <= 150 s | pass |
| G11f | Next cue changes the song | 1 cues in a row on one song | 1 | pass |
| G14a | Song energy fits its story role | 0 misfits | bed 1-2, build 2-3, hook 2-4, peak 3-4, outro 1-3; never 5 (trailer epic) | pass |
| G14b | Music arc: hook, explanation bed, peak on a reveal, outro | hook > bed > bed > bed > build > peak > build > peak > outro; bed 33%, bed+build 65%, peak 19% | first hook, last outro, 1-2 peaks each holding a reveal; bed >= 25%, bed+build >= 50%, peak <= 25% of narration | pass |
| G14c | Music changes land in pauses | 0 cue changes mid-word | 0 | pass |
| G14d | Every song is measured (loudness shape, attack) | 0 unmeasured | 0 | pass |
| G13a | Enough 3D reconstruction | 28 shots, 16% of runtime | >= 8 shots and >= 15% | pass |
| G13b | Every 3D set is built from named real sources | 1 sets, 0 without sources | 0 | pass |
| G13c | No 3D set or camera move reused whole | 0 reused, 0 repeated inside this video | 0 | pass |
| G10 | Story clock moves (minute by minute) | 21 stamps, first at 0s | >= 5, first <= 30 s | pass |

## Forced revisions (all must be fixed, then re-run)

- [G7] Number.tsx: rounded corners '17' (house style is hard edges)
