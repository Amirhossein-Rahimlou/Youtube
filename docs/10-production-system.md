# 10. Production system v2 (replaces the v1 render and docs/04)

Why v2 exists: video 001 v2 was rated under 1/10 by the owner. Diagnosis from its contact sheet:
one template on every frame (dimmed stock + left text), stock footage unrelated to the words (owls, swans,
water while the narration talks about cable debt), default "app card" boxes, TikTok-style burned captions.
That reads as AI-made. v2 fixes the system, not one video.

Bar: a viewer should not be able to tell this channel from the ones in docs/11 (MagnatesMedia,
Business Casual, Modern MBA, How Money Works, ColdFusion). Every rule below is measurable, and the
gates in `pipeline/review/gates.py` enforce it. A video that fails a gate is rejected and revised; it is
never shown to the owner and never uploaded.

This is the standard for every channel in this repo, not only Priced In. A new channel gets its own
`channels/<name>/` (channel.yaml, seo.yaml, competitors.yaml, manual-checks.yaml) and runs the same stages and gates.

## 1. Pipeline

| # | Stage | Runs where | Output | Gate |
|---|-------|-----------|--------|------|
| 0 | Learn from our own published videos | Actions: **Channel review** (weekly + before each video) | `research/channel/learn.md`, `audit.md` | G0: lessons answered in `lessons.md` (docs/12) |
| 1 | Competitor benchmark (monthly) | Actions: **Research** (`mode=competitors`) | `research/competitors/report.md` | - |
| 2 | Topic validation | Actions: **Research** (`mode=topic`) | `research/topics/<slug>/report.md` | score >= 75/100 and high potential (G9) |
| 3 | Script | writer session | `script.md`, `sources.md` | section 3 checklist |
| 4 | **Owner gate:** topic + script approval | project chat | - | human |
| 5 | Voice | Actions: **Produce video** | `build/timeline.json` | - |
| 6 | Asset needs + scout ("find before generate") | writer session + Actions: **Scout assets** | `scout.json`, `build/scout/*.jpg` | licenses filtered |
| 7 | Asset picks (reviewed on sheets) | writer session | `assets.json` | every pick seen on a sheet |
| 8 | Edit decision list | writer session | `shots.json` | plan gates G1-G7 |
| 9 | Render + mix | Actions: **Produce video** | MP4 + `build/review/sheet-*.jpg` | render gates R1-R9 |
| 10 | Visual review (forced revision loop) | reviewer session | `review/visual.json` | every shot pass, every axis >= 8 |
| 11 | **Owner gate:** watch the 720p preview from the release | project chat | `review/visual.json` `owner.video` | human |
| 11b | Thumbnails: 3 variants per docs/13 | Produce video (or **Thumbnail** workflow) | `build/review/thumbs.md`, `thumbs-sheet.jpg` | thumbnail gate T1-T12, sheet ticks, `owner.thumbnail` |
| 12 | Upload (private first) + thumbnail + captions + playlist, then release at the channel slot | Actions: **Publish video**, then **Go live** (docs/21) | `published.json` | final gates F-* + G4d voice license + upload gates U1-U22 |
| 13 | Owner makes it public, then starts **Test & Compare** with the 3 thumbnails (Studio, desktop only) | owner | - | human |
| 14 | Post-publish review (48 h, 7 d, 28 d) | Actions: **Channel review** | lessons for the next video | docs/12 targets |

Shorts (vertical, under 1 minute) run their own stages and gates on top of this system: docs/22.

The writer and reviewer sessions follow this document; mechanical work runs in GitHub Actions on the owner's
self-hosted Windows runner (docs/14).

## 2. Topic validation (stage 2)

`research.py topic` searches YouTube (2 years, medium + long videos) and scores the topic:

| Part | Points | How |
|------|--------|-----|
| Demand | 0-30 | median views of the top 10 existing videos (1M = 30, 300k = 22, 100k = 15) |
| Small-channel proof | 0-20 | videos on the topic from channels under 500k subs with views >= subs (5 each) |
| Gap / freshness | 0-20 | few big videos in the last 60 days = not saturated |
| RPM fit | 0-10 | business / finance = 10 |
| Asset availability | 0-20 | after scout: real licensed photo or logo for every named subject |

Pass: 75 (65 until video 001), and the topic must have **high potential**: median top-10 views >= 300k and at
least 3 small-channel wins (docs/15). Plan gate G9 blocks the edit otherwise. The report's table must also answer: which question the top videos leave open (our angle),
and what their titles/thumbnails look like (ours must differ).

## 3. Script standards

From the benchmark (docs/11): outliers are story-driven ("How X lost everything", "Why X can't survive"),
40% start with Why/How, median 7 words in the title, median length 16-33 minutes on the leaders.

- Length: 10-16 minutes for new videos (1,500-2,400 words). 8 minutes is the floor for mid-roll ads.
- Six beats: cold open (outcome first, 0:00-0:45), setup, the decision, the unravel (each step caused by
  the last), aftermath, lesson. One "decision" beat carries the story.
- Hook: the result or the biggest number in the first 5 seconds; title promise answered within 30 s.
- Open loops: at least 2 "hold on to that / remember this" lines paid off later; a re-hook every 2-3 minutes.
- Sentences under 15 words on average. Every number has a row in `sources.md`.
- Write for pictures: every sentence names something that can be shown (a person, a place, a document,
  a number). If a line cannot be shown, rewrite the line, do not fill it with stock.
- Voice: write `[pause]` before reveals; the voice step adds 0.6 s of silence there (music drop point).

## 4. Find before generate (stages 6-7)

For every visual, look for the real thing first, then make it:

1. **The real subject**: Wikimedia Commons, Openverse, Library of Congress, Internet Archive (PD),
   NASA, company logos on Commons (nominative use only). `match: exact`.
2. **Real data and documents set in our design**: charts from sourced numbers, court docket text,
   newspaper headline text with the outlet named. These are our own graphics of real facts.
3. **Stock footage** (Pixabay, Pexels) only for context beats, and only clips that show what the
   sentence says. `match: related` or `generic`. Generic is capped at 15% of runtime.
4. **Generated** imagery: never for real people or real events. Allowed only for textures and abstract
   backgrounds.

Scout sheets drop anything with a blocked license before a human/AI sees it. Every pick in
`assets.json` must be chosen by looking at the numbered sheet, never by keyword alone (that is what
put owls in video 001 v2). Fonts come from npm (`@fontsource`, OFL). SFX from Mixkit (free license),
music from incompetech (CC BY 4.0) until a paid library (Epidemic Sound or Artlist) is added.

### Legal rules (gate G4)

- Allowed licenses: public domain, CC0, CC BY, CC BY-SA, Pixabay, Pexels, Unsplash, LOC "no known
  restrictions", Mixkit, incompetech CC BY, OFL fonts, our own graphics.
- Blocked: any NC or ND, unknown license, news broadcast clips, film clips, other creators' videos,
  screenshots of paywalled articles, AI images of real people or events.
- Logos only to name the company being discussed; never in a way that implies endorsement.
- Credits for every CC BY/BY-SA asset and all music go into the description (`build/credits.md`).
- Voice: ElevenLabs free tier is non-commercial. Upload of a monetized video is blocked (G4d) until
  `voice_license: commercial` is set in `channels/economics/channel.yaml` after upgrading.

## 5. Edit standards (stage 8, gates G1-G7)

Each channel has its own visual system, picked by `theme` in `channels/<channel>/channel.yaml` (docs/15, docs/16).
Priced In uses "The Ledger"; Minute Zero uses "Case File" (docs/16). Visual system "The Ledger" (`pipeline/render/src/film/tokens.ts`): newsprint paper vs. ink-black stage,
Fraunces display serif, Inter Tight labels, JetBrains Mono numbers, one signature highlighter yellow,
red for losses. Hard edges, tape, stamps, price-tag labels. No rounded "app cards", no raw colors,
no system fonts (lint G7). Film grain and vignette over every frame to unify sources.

Shot types (`shots.json` `kind`): `photo` (full / print / pair), `clip`, `number`, `kinetic`,
`headline`, `docket`, `ledger`, `chapter`, `line`, `bars`, `map`, `logo` (single / versus),
`timeline`, `quote`, `endcard`, `plan` (floor-plan reconstruction, docs/16). `map` is the US by default and the world with `world: true` (focus by country name); it also draws routes
(`route: [{lon, lat}]`). Any video may add a story clock (`"clock"` in shots.json, docs/16).

| Gate | Rule | Why |
|------|------|-----|
| G1a | median shot <= 4.0 s | benchmark channels change the picture every 2-5 s |
| G1b | photo/clip <= 6.5 s, data shots <= 9 s | static frames lose viewers |
| G1d | >= 9 shots in the first 30 s | intro retention decides distribution |
| G1e | first change within 3 s | |
| G2a | >= 9 distinct shot types | no template look |
| G2b | no graphic type 3x in a row | |
| G2c | no type over 35% of runtime | |
| G2d | 50-88% hard cuts, rest motivated transitions (whip, zoom, push, flash, dip) | cuts on beats, effects only on scene changes and reveals |
| G3a-e | every shot says what it `shows`; photo/clip/logo carry `match`; generic <= 15%; >= 65% subject-specific | footage matches the words |
| G3f | the same photo or clip never shows twice within 3 minutes | repeated footage reads as filler (owner, 2026-11-20) |
| G4a-d | licenses, credits, voice | section 4 |
| G5 | every fact shot has `src` | trust, demonetization risk |
| G6a | 8-32 SFX per minute | sound design as punctuation, not noise |
| G6b | >= 4 music cues over 6 minutes | music changes with the story |
| G6c | >= 3 music drops before reveals | contrast: silence before the hit |
| G6e | every SFX <= 1.5 s (risers 2.5 s), no effect repeated within 0.3 s | effects are punctuation, never loops (owner, 001) |
| G6d | >= 3 chapter breaks | |
| G7 | design lint | |
| G8 | length 10-16 min (warning; R2 blocks under 8:00) | more mid-rolls; video 001 shipped at 8:12 |
| G10 | casefile theme: story clock has >= 1 stamp per 2 min (min 3), first within 30 s | the "minute by minute" promise (docs/16) |
| G11a | every song is in the lock, fits its cue's mood, and is not playful/comic (BANNED, BANNED_FEEL) | the owner heard 002's opener as "fun" (2026-11-20) |
| G11b | the opening song never opened any other video (all channels) | 001 and 002 opened with the same song |
| G11c | <= 50% of songs shared with the previous video of the channel | every video has its own soundtrack |
| G11d | cold-open music length differs from the previous video's by >= 5 s | same song + same length read as a copy |
| G11e | no music cue over 150 s | a long loop tires the ear |
| G11f | back-to-back cues never repeat a song | |
| G14a | every song's energy fits its story role (bed 1-2, build 2-3, hook 2-4, peak 3-4, outro 1-3); energy 5 never | 002 played trailer-epic songs under explanation (owner, 2026-11-20) |
| G14b | arc: first cue hook, last outro, 1-2 peaks each holding a reveal; bed >= 25%, bed+build >= 50%, peak <= 25% | music follows the story, not one mood throughout |
| G14c | every music change lands in a pause, never inside a word | |
| G14d | every song measured (library.py analyze: loudness shape, attack rate) | levels and start points come from measurements |
| G12 | >= 50% of the look slots differ from the previous video of the channel | 002 looked like 001 with another topic (owner, 2026-11-20) |
| G13a-c | Minute Zero: >= 8 scene3d shots and >= 15% of runtime; every set lists real sources; no set geometry or camera move reused whole from any video (docs/18) | owner, 2026-11-20: detailed 3D from real plans, nothing repeated |

No burned-in subtitles (they read as Shorts/TikTok); the SRT is uploaded as closed captions instead.
On-screen text is reserved for numbers, names, dates and the one key line per beat (`kinetic`).

### Sound (automatic from the edit)

- Voice at full level. Music levels are measured, relative to the narration (section 5d): bed -25 LU under
  speech, +7 dB in pauses, music alone (before the first word, end card) at most voice -6 LU. Fast attack, slow release.
- Music cue per story beat: a mood for colour (`tension`, `pulse`, `rise`, `dark`, `warm`, `resolve`) and a role
  for energy and level (section 5d). Crossfades by role: peak hits in 0.35 s, bed 2 s, outro 2.5 s.
- `reveal: true` on a shot: riser 1.6 s before, music cut to silence 0.75 s before, impact on the cut.
- Effects are trimmed at fetch (`library.py` PLAY caps), loudness-normalized to -20 LUFS (peak ceiling -3 dBFS), and
  play only for their trimmed length. One hit per number: no ticking, counting or beeping under numbers (owner feedback on 001).
- Effects are felt, never louder than the content (owner feedback 2026-11-25: transitions too "bold" and repetitive).
  Level per id is relative to the measured narration (`prepare_film.mjs` SFX_LU): transitions 12-13 LU under the
  voice, textures 11-14 LU, accents (number lands, stamps) 7-9 LU, and 4 dB less when a word is being spoken.
  Gate R10 measures the effects stem: >= 6 LU under the voice during speech (5th percentile), never closer than
  3 LU, and the median effect no quieter than voice -22 LU.
- No effect sounds repeated (gate G6f): `library.py scout` keeps 5 takes per id (soft takes first; trailer-style
  takes banned except riser/boom/impact); `prepare_film.mjs` plays the least recently used take, never the same take
  within 20 s, with +-1 semitone pitch and +-1.5 dB level variation per hit (game-audio practice against
  repetition). No single take may be more than 12% of a video's effects.
- Per shot type: impact on numbers landing, typewriter + stamp hit on dockets, paper on headlines,
  whoosh/whip on motion transitions, ticks on timelines, pops on map pins.
- Final loudness -14 LUFS integrated, true peak <= -1 dBTP (R5).

### 5b. Music per video (gate G11)

`pipeline/audio/library.py` keeps a pool of serious Kevin MacLeod songs per mood (`SONGS`; the Sound library
workflow drops any that do not download or whose incompetech "feel" is playful). `pipeline/audio/music.py pick
<videoDir>` turns the mood cues in shots.json into songs and writes `<videoDir>/music.json`: the opening song is one
no video has opened with, then songs the previous video did not use, then songs no video used, never the same song
twice in a row. A cue can force a song with `"song": "<id>"`. `music.py pick --force` re-picks. music.json is kept
in the repo, so the next video knows what this one used. "warm" means reflective, never cheerful.

### 5d. Score follows the story (gates G14, R8, R9)

Owner feedback 2026-11-20 on 002: after the playful opener of 001, 002 swung to songs that were too epic and too
loud for an explanation; music and words are one thing and must move together. Measured cause: 5 of 002's 10
songs were trailer-epic (Action + Epic + Driving + Intense), and the old fixed gains put the music only about 8 LU
under the voice (documentary practice is 20-25 LU).

1. **Energy.** Every song has an energy 1-5 (library.py `energy_of`: incompetech feel tags, refined by the
   measured attack rate). Energy 5 is never used on any channel.
2. **Roles.** Every cue has a story role. music.py derives it (first = hook, last = outro, the cue with the most
   `reveal: true` shots = peak, a second peak only in videos over 8 min, the cue before a peak = build, the rest =
   bed); a cue may set `"role"` in shots.json to override.

| Role | Energy | Under speech | What it does |
|---|---|---|---|
| hook | 2-4 (needs motion or intrigue) | -18 LU | cold open; plays alone before the first word |
| bed | 1-2 | -25 LU | explanation; the voice carries the video |
| build | 2-3 | -22 LU | rising toward a reveal |
| peak | 3-4 | -19 LU | the big turn; the song's loudest moment lands on the reveal |
| outro | 1-3 | -21 LU | landing; back-timed so the song really ends with the video |

3. **Where in the song.** `library.py analyze` measures each song (per-second loudness, onsets per minute,
   level in the voice band). music.py starts a bed at the calmest stretch, a build on a rising stretch, lines up
   a peak's loudest 4 s with the reveal, and back-times the outro.
4. **Mix.** Songs are normalized to -16 LUFS with a 1-4 kHz cut (a pocket for the voice) at fetch.
   prepare_film.mjs measures the narration and sets each cue's gain from the role table and the loudness of the
   part that plays. +7 dB in pauses >= 0.6 s, +13 dB alone, never above voice -6 LU; silence 0.75 s before reveals.
   Cue changes move to the nearest pause.
5. **Gates.** Plan: G14a-d. Render: the workflow renders a music-only stem; R8a median music >= 18 LU under the
   voice, R8b 5th percentile >= 10 LU, R8c music in pauses <= voice - 3 LU, R8d peak >= bed + 3 LU and hook >= bed
   + 2 LU (the music really follows the story). R9: Gemini listens to four clips of the final mix (hook, bed, peak,
   outro; kept in build/review/music-*.mp3) and scores fit, balance, intensity, transitions, quality; every axis
   >= 8/10 or the video is blocked (warning only if Gemini is unavailable; then a person listens to the clips).

Upgrade path when money allows: Epidemic Sound / Artlist (stems: drop the melody under speech). Free upgrade:
YouTube Audio Library tracks added by hand to the library.

### 5c. Look per video (gate G12)

The channel theme (tokens.ts) is the brand; shots.json `"look"` is how one video wears it, so two videos never look
like copies. Slots and variants (`src/film/look.ts`; first = default):

| Slot | Variants |
|---|---|
| accent | `marker` (theme signature), `cyan`, `orange`, `lime` |
| paper | `newsprint`, `slate`, `kraft` |
| chapter | `numeral` (paper, giant numeral), `slate` (ink card, outline numeral, accent bar), `band` (accent band wipes across ink, title on the band) |
| ledger | `stamps` (paper table, rubber stamps), `tally` (ink, accent bars, mono values) |
| number | `center` (odometer), `split` (left-aligned, drawn rule, label below), `tag` (swinging price tag) |
| kinetic | `slam` (words slam up), `focus` (centered, words sharpen out of a blur, accent underline), `type` (typed with a caret, accent words in a block) |
| photo | `print` (taped, tilted print), `plate` (straight plate, thin accent frame, mono caption) |
| grade | `neutral`, `warm`, `cool`, `mono` (photos and footage) |

Change at least half the slots from the previous video of the channel (G12), and pick variants that fit the topic
(002 Nvidia: cyan, slate chapters, tally, split, plate, cool; 003 Costco: orange, kraft, numeral, stamps, center, focus,
print, warm; 004 Temu: lime, slate paper, band, tally, tag, type, plate, neutral; the band, tag and type variants were
added for 004 because those slots had used every variant). When a slot has had every variant, add a new variant
instead of cycling back to the previous video's.

## 6. Review loop (stage 10)

After a render passes R1-R9, the reviewer opens every `build/review/sheet-*.jpg` (one frame per shot,
labelled with the shot id and what it should show) and writes `review/visual.json`:

```json
{"render": "render-001-qvc-bankruptcy-12",
 "scores": {"relevance": 9, "variety": 8, "typography": 9, "motion": 8, "sound": 8, "brand": 9, "legal": 10, "hook": 8},
 "notes": {"motion": "..."},
 "shots": [{"id": "s001", "verdict": "pass"}, {"id": "s014", "verdict": "fail", "note": "clip shows a forest, line is about cable"}]}
```

The final gate (`gates.py final`, run by upload.py before every upload) also needs: the thumbnail gate passed
(F-thumbs), the five thumbnail sheet ticks in `visual.json` `thumbs.checks` (F-thumb-review), and the owner's own
approval of the video and the picked thumbnail recorded in `visual.json` `owner` as `approved <date>` (F-owner).
Record the owner's approval only after he gives it in his own words.

Axes are scored against the benchmark channels, not against our older videos. Any `fail` shot or any
axis under 8 is a forced revision: fix `shots.json` / `assets.json`, re-render, re-review. Only a full
pass goes to the owner. Each round is logged in `review/log.md` (what failed, what changed).

## 7. Files per video

```
videos/<channel>/<id>/
  script.md, sources.md          stage 3
  lessons.md                     stage 0 (answers to research/channel/learn.md lessons)
  publish.json                   title, tags, thumbnails[] (3 variants, docs/13), thumbnail_pick
  scout.json                     stage 6 (asset needs)
  assets.json                    stage 7 (picks)
  shots.json                     stage 8 (the edit)
  review/visual.json, log.md     stage 10
  published.json                 stage 12 (YouTube id, privacy, render tag)
  build/                         generated: timeline, scout sheets, review sheets and gate reports, credits
```
