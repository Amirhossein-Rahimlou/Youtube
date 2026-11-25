# 23. Animation craft and audience retention (owner request 2026-11-25)

Amir: "make the animations much more professional, and raise our standards for pulling viewers in and keeping them."
These rules are core (all channels) and are gated in `pipeline/review/craft.py`. They apply from the video number in
`channels/<ch>/channel.yaml` `edit.craft_from` (Minute Zero from 002, Priced In from 006), so videos already scripted
keep the rules they were made under.

Sources studied: AIR Media-Tech's analysis of retention editing across 100 channels
(https://air.io/en/youtube-hacks/advanced-retention-editing-cutting-patterns-that-keep-viewers-past-minute-8),
OverseerOS on story loops and re-hooks (https://www.overseeros.com/blog/youtube-retention-architecture,
https://www.overseeros.com/blog/addictive-storytelling-youtube), our own benchmark (docs/11), and standard film grammar
(shot scale, 180-degree rule, motivated light) used by the 3D documentary channels we copy (Fern style, docs/18).

## 1. Retention (G17)

Mark the script (`script.md`) with HTML comments; the voice never reads them.

| Marker | Meaning |
|---|---|
| `<!-- stakes -->` | what is at stake (lives, money, a mystery), said in the first two sentences |
| `<!-- open: id -->` | a question the viewer now wants answered (open loop) |
| `<!-- close: id -->` | where that question is answered |
| `<!-- rehook -->` | a section ending that turns toward the next question |

| Gate | Rule | Why |
|---|---|---|
| G17a | stakes by word 40 (about 15 s) | viewers decide in the first 15 s; stakes keep them past 0:30 (YouTube "intro" metric > 50%) |
| G17b | >= 3 open loops, every one paid off | the story loop: stakes, big question, surprise, answer one, open the next |
| G17c | a new question or re-hook at least every 300 words (about 2 min) | drops happen when a loop closes with nothing new open |
| G17d | no intro filler in the first 150 words ("welcome", "in this video", "subscribe" ...) and no goodbye in the last 80 | filler and goodbyes are where the graph falls |
| G17e | sentences mean <= 17 words, none over 32 | spoken pacing; one idea per sentence |
| G17f | a visual reset at least every 40 s: change of place, level, shot scale or shot type | a static stretch past about 40 s flattens the graph |

Writing habits (not gated): open in the middle of the action; give a person to follow early (a name, a job, a
detail); answer "why should I care" before "what happened"; end each section on a turn; keep the ending short and
point to the next video on the end card.

## 2. 3D animation craft (G16)

| Gate | Rule |
|---|---|
| G16a | the camera always moves (push, drift, crane, orbit); a lock-off only as `"hold": true` up to 3 s |
| G16b | shot scale varies: no 6 shots in a row at one scale; film mode >= 50% medium/close and >= 20% close-ups |
| G16c | screen direction: back-to-back shots of the same place stay on one side of the action (yaw jump <= 150 deg) unless `"cross": true` |
| G16d | >= 3 focal lengths: wide 18-28 mm for places, 32-40 for action, 50-85 for faces and clues |
| G16e | film mode: >= 50% of story shots show a person near the camera's target at that minute |
| G16f | film mode: practical lights on every level people use, and haze in every set with people |
| G13d-f | animated rigs, no walking through furniture, human speed on screen (docs/18 section 6) |

Render defaults (render.py, scene.py): AgX filmic colour, 180-degree motion blur, depth of field on, volumetric haze
from the set, motivated "practicals" (each light has a source you can see: floodlight, tube, screen, alarm panel).

Shot grammar for every scene (not gated, checked on the visual review sheet):
1. Establish wide (where are we, what time), then medium on the action, then close on the person or the clue.
2. Cut on action (a door opens, a hand moves) and match-cut between places on shape or movement.
3. Foreground elements pass the lens for parallax (rails, pipes, door frames) on moving shots.
4. People react: someone looks up at a sound before we see its cause; alarms make people stand and turn.
5. Colour script per act: calm cold blue, then amber warnings, then red fire; one dominant colour per scene.
6. Sound leads picture: the next scene's sound starts 0.5-1 s before the cut (J-cut).
