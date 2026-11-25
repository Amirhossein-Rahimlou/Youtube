# Review gates: plan - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| G2b | No graphic type 3x in a row | 0 runs | 0 | pass |
| G2d | Transition mix | 84% hard cuts | 50-88% cuts, rest motivated transitions | pass |
| G3a | Every shot states what it shows | 0 missing | 0 | pass |
| G3b | Every photo/clip/logo has a match level | 0 missing | exact|related|generic | pass |
| G3c | Generic stock share | 0% | <= 15% of runtime | pass |
| G3e | Generic only for footage | 0 | 0 | pass |
| G3g | Years print as years | 0 unmarked | 0 | pass |
| G4a | Every asset licensed for commercial use | 0 problems | 0 | pass |
| G4b | Sound licenses | 0 problems | 0 | pass |
| G4c | Credits file for the description | present | build/credits.md | pass |
| G4d | Voice licensed for monetization | gemini gemini-2.5-flash-preview-tts: commercial | commercial (Kokoro, or a paid ElevenLabs plan) | pass |
| G5 | Every on-screen fact is sourced | 0 unsourced | 0 | pass |
| G6e | SFX are short, never looped or stacked | 0 too long, 0 stacked | <= 1.5 s each (risers 2.5 s), no repeats within 0.3 s | pass |
| G7 | Design system lint | 0 issues | 0 | pass |
| G11a | Every song is licensed, serious, and fits its mood | 0 bad | 0 (no playful or comic songs) | pass |
| G11e | No song runs too long | longest cue 25 s | <= 150 s | pass |
| G11f | Next cue changes the song | 1 cues in a row on one song | 1 | pass |
| G14a | Song energy fits its story role | 0 misfits | bed 1-2, build 2-3, hook 2-4, peak 3-4, outro 1-3; never 5 (trailer epic) | pass |
| G14c | Music changes land in pauses | 1 cue changes mid-word | 0 | FAIL |
| G14d | Every song is measured (loudness shape, attack) | 0 unmeasured | 0 | pass |
| S-format | shots.json is a Short | short | "format": "short" | pass |
| S0 | Idea proven (parent long video's topic) | 003-costco-13-billion: high potential | parent passed G9, or a standalone idea with research/shorts-topics/<slug> >= 70 | pass |
| S1 | Length in the channel band | 41.4 s narration | 30-120 s (shorts.yaml length_s), hard cap 175 s | pass |
| S2a | Voice starts at once | first word at 0.00 s | <= 0.3 s | pass |
| S2b | Hook picture moves or shows the subject | photo | photo, clip, 3D, map or a number/document graphic; never a title card, logo or kinetic text alone | pass |
| S2c | Hook line readable on mute | 'Still $1.50 since 1985' | shots.json hook.text, 2-7 words (the topic on mute) | pass |
| S2d | First sentence is short and concrete | 9 words: 'A Costco hot dog and soda cost one fifty.' | <= 14 words, a number, name or conflict; no greeting or 'did you know' | pass |
| S2e | First visual change | 1.1 s | <= 1.6 s | pass |
| S3a | Median shot length | 2.16 s | 0.9-2.6 s | pass |
| S3b | No shot holds too long | 0 too long | <= 4 s (3D, map, chart <= 5.5 s) | pass |
| S3c | No flash frames | 0 under 0.5 s | >= 0.5 s | pass |
| S3d | Shot types | 6 | >= 4 | pass |
| S3e | No type dominates | photo 46% | <= 45% (real footage may lead) | pass |
| S4a | Captions cover the voice | 57 cards, 90% of narration | >= 85% | pass |
| S4b | Caption cards are short | 0 over 3 words | <= 3 words | pass |
| S4c | Numbers shown as figures | ok | every spoken number mapped (shots.json captions.map) | pass |
| S5a | Real pictures carry the Short | 58% photo/clip/3D/map | >= 45% (shorts.yaml real_share) | pass |
| S5b | Little text-only screen time | 0% kinetic | <= 20% | pass |
| S6a | No end card or outro | tail 0.3 s, last shot photo | no endcard or chapter, no logo at the end, <= 0.6 s after the last word | pass |
| S6b | Loop line planned | ends on 'still costs one fifty', which runs straight into th | short.json loop: how the last line runs back into the first | pass |
| S6c | Fast ending | last shot 2.2 s | <= 3 s | pass |
| S6d | No subscribe or like requests | 0 lines | 0 (a CTA costs retention; the related-video link does the work) | pass |
| S10a | No picture repeated (except the loop shot) | 0 repeats | 0 | pass |
| S10b | No effect take repeated within 20 s | 0 | 0 | pass |
| S7 | Voice pace | 151 words/min | 145-215 words/min | pass |

## Forced revisions (all must be fixed, then re-run)

- [G14c] controlled-chaos at 25.1 s starts inside a word: move the cue anchor to a sentence start
