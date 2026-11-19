# Review gates: plan - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| G9 | Topic has high potential | demand 30/30, subtotal 60 | high_potential in research/topics/<slug>/data.json (median top-10 >= 300k, >= 3 small-channel wins) | pass |
| G0 | Lessons from published videos applied | report 0 d old, 0 lessons, 0 unanswered | learn.json <= 14 days old; every lesson id answered in lessons.md | pass |
| G1a | Median shot length | 3.48 s | <= 4.0 s | pass |
| G1b | No over-long shot | 5 too long | photo/clip <= 6.5 s, data <= 9 s | FAIL |
| G1c | No flash-frame shots | 2 under 0.9 s | >= 0.9 s | FAIL |
| G1d | Hook density (first 30 s) | 10 shots | >= 9 shots in 0:00-0:30 | pass |
| G1e | First visual change | 2.9 s | <= 3.0 s | pass |
| G2a | Distinct shot types | 13 | >= 9 | pass |
| G2b | No graphic type 3x in a row | 0 runs | 0 | pass |
| G2c | No type dominates | clip 25% | <= 35% of runtime | pass |
| G2d | Transition mix | 74% hard cuts | 50-88% cuts, rest motivated transitions | pass |
| G3a | Every shot states what it shows | 0 missing | 0 | pass |
| G3b | Every photo/clip/logo has a match level | 0 missing | exact|related|generic | pass |
| G3c | Generic stock share | 1% | <= 15% of runtime | pass |
| G3d | Subject-specific visuals | 70% | >= 65% (real subject or our sourced data) | pass |
| G3e | Generic only for footage | 0 | 0 | pass |
| G4a | Every asset licensed for commercial use | 0 problems | 0 | pass |
| G4b | Sound licenses | 0 problems | 0 | pass |
| G4c | Credits file for the description | present | build/credits.md | pass |
| G4d | Voice licensed for monetization | gemini gemini-2.5-flash-preview-tts: commercial | commercial (Kokoro, or a paid ElevenLabs plan) | pass |
| G5 | Every on-screen fact is sourced | 0 unsourced | 0 | pass |
| G6a | SFX density | 11.6/min | 8-32 per minute | pass |
| G6e | SFX are short, never looped or stacked | 0 too long, 0 stacked | <= 1.5 s each (risers 2.5 s), no repeats within 0.3 s | pass |
| G6b | Music changes with the story | 10 cues | >= 4 cues (> 6 min) | pass |
| G6c | Music drops before reveals | 6 | >= 3 | pass |
| G6d | Chapter breaks | 8 | >= 3 | pass |
| G8 | Target length 10-16 min | 11.0 min | 10-16 min (script 1,500-2,400 words) | pass |
| G7 | Design system lint | 0 issues | 0 | pass |

## Forced revisions (all must be fixed, then re-run)

- [G1b] s045 (clip) holds 8.5 s: split it or add a second visual
- [G1b] s117 (number) holds 10.0 s: split it or add a second visual
- [G1b] s138 (logo) holds 8.1 s: split it or add a second visual
- [G1b] s153 (photo) holds 6.7 s: split it or add a second visual
- [G1b] s169 (number) holds 11.3 s: split it or add a second visual
- [G1c] s007 is 0.72 s
- [G1c] s165 is 0.86 s
