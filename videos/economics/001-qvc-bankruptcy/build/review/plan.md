# Review gates: plan - PASS

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| G1a | Median shot length | 3.00 s | <= 4.0 s | pass |
| G1b | No over-long shot | 0 too long | photo/clip <= 6.5 s, data <= 9 s | pass |
| G1c | No flash-frame shots | 0 under 0.9 s | >= 0.9 s | pass |
| G1d | Hook density (first 30 s) | 11 shots | >= 9 shots in 0:00-0:30 | pass |
| G1e | First visual change | 2.2 s | <= 3.0 s | pass |
| G2a | Distinct shot types | 13 | >= 9 | pass |
| G2b | No graphic type 3x in a row | 0 runs | 0 | pass |
| G2c | No type dominates | clip 25% | <= 35% of runtime | pass |
| G2d | Transition mix | 72% hard cuts | 50-88% cuts, rest motivated transitions | pass |
| G3a | Every shot states what it shows | 0 missing | 0 | pass |
| G3b | Every photo/clip/logo has a match level | 0 missing | exact|related|generic | pass |
| G3c | Generic stock share | 1% | <= 15% of runtime | pass |
| G3d | Subject-specific visuals | 72% | >= 65% (real subject or our sourced data) | pass |
| G3e | Generic only for footage | 0 | 0 | pass |
| G4a | Every asset licensed for commercial use | 0 problems | 0 | pass |
| G4b | Sound licenses | 0 problems | 0 | pass |
| G4c | Credits file for the description | present | build/credits.md | pass |
| G4d | Voice licensed for monetization | ElevenLabs free tier (non-commercial) | paid ElevenLabs plan | warn |
| G5 | Every on-screen fact is sourced | 0 unsourced | 0 | pass |
| G6a | SFX density | 15.5/min | 8-32 per minute | pass |
| G6b | Music changes with the story | 8 cues | >= 4 cues (> 6 min) | pass |
| G6c | Music drops before reveals | 8 | >= 3 | pass |
| G6d | Chapter breaks | 6 | >= 3 | pass |
| G7 | Design system lint | 0 issues | 0 | pass |

## Forced revisions (all must be fixed, then re-run)

- [G4d] Upgrade ElevenLabs to a paid plan, then set voice_license: commercial in channels/economics/channel.yaml
