# Review gates: plan - PASS

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| G9 | Topic has high potential | demand 30/30, subtotal 60 | high_potential in research/topics/<slug>/data.json (median top-10 >= 300k, >= 3 small-channel wins) | pass |
| G0 | Lessons from published videos applied | report 4 d old, 0 lessons, 0 unanswered | learn.json <= 14 days old; every lesson id answered in lessons.md | pass |
| G1a | Median shot length | 3.37 s | <= 4.0 s | pass |
| G1b | No over-long shot | 0 too long | photo/clip <= 6.5 s, data and 3D <= 9 s | pass |
| G1c | No flash-frame shots | 0 under 0.9 s | >= 0.9 s | pass |
| G1d | Hook density (first 30 s) | 9 shots | >= 9 shots in 0:00-0:30 | pass |
| G1e | First visual change | 1.2 s | <= 3.0 s | pass |
| G2a | Distinct shot types | 13 | >= 9 | pass |
| G2b | No graphic type 3x in a row | 0 runs | 0 | pass |
| G2c | No type dominates | kinetic 21% | <= 35% of runtime | pass |
| G2d | Transition mix | 69% hard cuts | 50-88% cuts, rest motivated transitions | pass |
| G3a | Every shot states what it shows | 0 missing | 0 | pass |
| G3b | Every photo/clip/logo has a match level | 0 missing | exact|related|generic | pass |
| G3c | Generic stock share | 1% | <= 15% of runtime | pass |
| G3d | Subject-specific visuals | 78% | >= 65% (real subject or our sourced data) | pass |
| G3e | Generic only for footage | 0 | 0 | pass |
| G3g | Years print as years | 0 unmarked | 0 | pass |
| G3f | No footage repeated within 3 minutes | 0 repeats | 0 | pass |
| G4a | Every asset licensed for commercial use | 0 problems | 0 | pass |
| G4b | Sound licenses | 0 problems | 0 | pass |
| G4c | Credits file for the description | present | build/credits.md | pass |
| G4d | Voice licensed for monetization | gemini gemini-2.5-flash-preview-tts: commercial | commercial (Kokoro, or a paid ElevenLabs plan) | pass |
| G5 | Every on-screen fact is sourced | 0 unsourced | 0 | pass |
| G6a | SFX density | 13.4/min | 8-32 per minute | pass |
| G6e | SFX are short, never looped or stacked | 0 too long, 0 stacked | <= 1.5 s each (risers 2.5 s), no repeats within 0.3 s | pass |
| G6b | Music changes with the story | 9 cues | >= 4 cues (> 6 min) | pass |
| G6c | Music drops before reveals | 3 | >= 3 | pass |
| G6d | Chapter breaks | 10 | >= 3 | pass |
| G8 | Target length 10-16 min | 11.2 min | 10-16 min (script 1,500-2,400 words) | pass |
| G7 | Design system lint | 0 issues | 0 | pass |
| G11a | Every song is licensed, serious, and fits its mood | 0 bad | 0 (no playful or comic songs) | pass |
| G11b | Opening song is new | gustav-sting | never opened another video | pass |
| G11c | Soundtrack differs from the previous video | 0% of songs shared with 002-nvidia-without-jensen | <= 50% | pass |
| G11d | Cold-open music is not the same length as last time | 42 s vs 50 s (002-nvidia-without-jensen) | >= 5 s apart | pass |
| G11e | No song runs too long | longest cue 127 s | <= 150 s | pass |
| G11f | Next cue changes the song | 1 cues in a row on one song | 1 | pass |
| G14a | Song energy fits its story role | 0 misfits | bed 1-2, build 2-3, hook 2-4, peak 3-4, outro 1-3; never 5 (trailer epic) | pass |
| G14b | Music arc: hook, explanation bed, peak on a reveal, outro | hook > bed > bed > bed > bed > build > peak > bed > outro; bed 65%, bed+build 78%, peak 8% | first hook, last outro, 1-2 peaks each holding a reveal; bed >= 25%, bed+build >= 50%, peak <= 25% of narration | pass |
| G14c | Music changes land in pauses | 0 cue changes mid-word | 0 | pass |
| G14d | Every song is measured (loudness shape, attack) | 0 unmeasured | 0 | pass |
| G12 | Look differs from the previous video | 8/8 slots differ from 002-nvidia-without-jensen | >= 50% of look slots | pass |
