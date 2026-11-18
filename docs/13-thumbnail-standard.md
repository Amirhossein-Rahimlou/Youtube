# 13. Thumbnail standard

The thumbnail decides whether anyone sees the video. Every video ships **3 thumbnail variants** that pass the gate
below. YouTube Test & Compare picks the winner by watch-time share. This standard applies to every channel.

Sources:
- vidIQ, study of 500 breakout videos (2026): median 5 words of overlay text; 56% use high contrast; avoid YouTube's red/white/black; keep the bottom-right corner free.
- Video 001 lesson: the first redesign wrote "$14B EMPIRE", the hook of the #1 competitor video ("QVC: How a $14B Shopping Empire Died"). Copying the leader's packaging makes us the second result for the same promise, so T12 checks it.
- vidseeds (2026): 0-4 words (2-3 is best); test at 15% zoom and in grayscale; keep the key element out of the bottom-right 18%; the thumbnail must match the first 15 seconds.
- Benchmarks: an impressions CTR of 4-6% is solid and 8% or more is strong. If retention collapses in the first 20 s, the thumbnail misled the viewer.

## The idea (decided before any pixel)

1. **One promise.** The thumbnail shows *what is at stake*. The title says *why*. They complement each other and never repeat each other.
2. **One focal subject.** For a business story, the subject is the company's own logo or its product, big. Use two subjects only in a "versus" layout.
3. **A visible change.** Show the story as a state: a cracked logo, a trend arrow, a winner and a loser.
4. **Truth.** Every number comes from sources.md. Every claim must pay off in the first 60 s of the video.

## Layouts (pipeline/render/src/film/Thumb.tsx)

| Layout | Use for | Composition |
|---|---|---|
| `hero` | collapse, boom, a single number | Brand logo or photo on the left, about 620x580. An optional trend arrow sits across the logo. 1-3 lines of heavy caps are in the right column. |
| `versus` | A replaced B, A copied B | A loser (dimmed, cracked) and a winner (glowing). One line of caps across the top, with "VS" between them. |

Rules the component enforces by construction:
- Text uses Inter Tight 900 in caps, with a 16 px ink stroke and a drop shadow. It is marker yellow, paper white or alert orange-red, in one or two colours per thumbnail.
- The background is a saturated radial gradient: teal, navy, orange or purple. Grain texture and a vignette sit on top. The background is never YouTube red, white or black.
- Nothing is placed in the duration-badge corner (x > 1050, y > 590).

## Gate (pipeline/review/thumb_gate.py): every variant

| | Check | Target |
|---|---|---|
| T1 | Size and format | 1280x720 PNG, under 2 MB |
| T2 | Overlay text is short | 1-4 words |
| T3 | Text adds to the title | at most 1 word shared with the title |
| T4 | Numbers are sourced | every number is in sources.md or the intro (within 5%) |
| T5 | Readable on a phone | smallest line >= 110 px at 1280 wide (about 9 px cap height at 168 px) |
| T6 | One focal subject | hero: 1, versus: 2 |
| T7 | Badge corner free | <= 0.2% edge pixels in x > 1050, y > 590 |
| T8 | Grayscale contrast | RMS luminance contrast >= 0.18 |
| T9 | Saturated | Hasler-Süsstrunk colourfulness >= 40 |
| T10 | Stands out from the YouTube interface | <= 35% of pixels are near-white, near-black or pure red |
| T11 | House style | a known layout and background |
| T12 | Differs from the competitors | at most 1 word shared with any top-10 title in `research/topics/<slug>/data.json` (topic words such as "QVC" excluded) |

The video passes when the picked variant passes and at least 3 variants pass. The gate writes
`build/review/thumbs.md` and `thumbs-sheet.jpg`. The sheet shows each variant at full size, at 320 px (mobile Home) and at 168 px (Suggested).

## Visual review (manual, on thumbs-sheet.jpg)

Tick each one in `review/visual.json` under `thumbs.checks` (keys `readable_168`, `no_collision`, `bg_not_brand`,
`one_idea_each`, `paid_off_60s`) before the owner sees the sheet. Final gate F-thumb-review blocks the upload until all
five are true, and F-owner blocks it until `owner.thumbnail` records the owner's approval:
- [ ] At 168 px, the subject and every word can be identified within 1 second.
- [ ] The text does not collide with the logo or the arrow, and the arrow does not cover the logo's wordmark.
- [ ] The background colour is not the brand's own colour (a teal logo never sits on teal).
- [ ] The three variants differ in one main idea each, for example the number, the rival or the debt.
- [ ] Each variant's promise is paid off within the first 60 s of the video.

## After upload

1. Set the picked variant (Thumbnail workflow, `set: true`).
2. After the video is public, start YouTube Studio **Test & Compare** with all 3 variants. This step is desktop only, so the owner does it.
3. After 7 days, record the CTR of each variant in the video's lessons.md. The learn module (docs/12) reads CTR from the analytics API.
4. If CTR stays under 4% at 1,000 impressions while retention is fine, make a new variant. The weakest part is the idea, not the colours.
