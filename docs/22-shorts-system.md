# 22. Shorts system (every channel)

Owner request 2026-11-25: every channel, live or planned, gets Shorts. Goal: high views and many new viewers. Shorts
must look real (filmed, sourced, documentary), never AI-made. Before building, study the successful Shorts of each
niche and copy what works; then turn it into rules and gates that every Short passes.

This document is the standard. The code is:

| Part | File |
|---|---|
| Rules per channel (formats, hooks, length, cadence, benchmark channels) | `channels/<channel>/shorts.yaml`; templates for channels 3-5 in `channels/candidates/<name>.shorts.yaml` |
| Shorts benchmark of a channel's rivals (monthly) and standalone idea check | `pipeline/research/research.py shorts` / `shortstopic`, Research workflow modes `shorts`, `shortstopic` |
| Planner: next format, new Short folder, calendar, moments of a long video | `pipeline/shorts/shorts.py` |
| Vertical render 1080x1920 (all 17 shot kinds, word captions, hook line, story clock) | `pipeline/render/src/film/Short.tsx`, composition `Short`; `prepare_film.mjs` with shots.json `"format": "short"` |
| Gates S0-S10, SR1-SR7, SU1-SU12, final | `pipeline/review/short_gates.py` |
| Workflows | **Produce short** (`produce-short.yml`), then **Publish video** (same as long, detects a Short) |

## 1. What the research says (Nov 2026)

Money first, because every decision is judged by income:

- **Shorts pay little per view.** Shorts RPM is 3-14% of long-form RPM in most niches; about $0.33 per 1,000 views
  for a US audience, $0.15-0.25 for a mixed one (AIR Media-Tech, 274 channels, Sept 2026). 1M Shorts views is about
  $300. Long-form pays 7-33 times more per view.
- **From 1 February 2027 Shorts pay nothing below 10 million qualified Shorts views in 90 days** (per channel; ads
  and Premium sharing). Below it the channel stays in YPP and earns on long videos only. New channels enter YPP with
  8,000 qualified watch hours in 365 days, or 20 million qualified Shorts views in 90 days (YouTube blog, Aug 10 2026).
- **So a Short's job is the funnel**: reach new viewers in the Shorts feed (61% of all organic views in 2026,
  Metricool, 799,718 videos) and send them to the long video where the money is. With a related-video link,
  Short-to-long conversion went from 0.04% to about 0.5% (AIR, 18,000 channels).
- **The mix matters.** Best results at Shorts = 25-40% of uploads; above 55% long-form suffers (AIR). About 5 Shorts a
  month lifted long-form views 46%; at 35+ a month the lift disappeared (Metricool). Business channels gained 39% more
  subscribers with a mix; science channels gained nothing (AIR), so the space channel keeps Shorts lighter.
- **Policy.** Since 2026-07-16 YouTube does not monetize repetitive, template-based or mass-produced videos (AI or
  not), emotionally manipulative "shock" videos, or AI personas of real people talking finance, law or health
  (TechCrunch, 2026-07-20). Every Short must differ in format, hook, look and music from the one before (gate S8).

How Shorts are ranked and what the winners share (1of10, Shortimize, Gyre, EasyViral, Revid, 2026; vendor data, so
used as ranges, and our own measurements in `research/shorts/<channel>/report.md` win where they differ):

- The swipe decision falls in the first 1-2 s. "Viewed vs swiped away" 70-79% is working, 80%+ strong.
- Average percentage viewed: 80-90% for Shorts under 35 s, 60-75% for 60 s+; loops push it over 100%.
- A view counts on any start since 31 March 2025; engaged views (no loops) drive revenue and retention numbers.
- Length: 30-60 s had the best median views in a 1,603-post space channel (Revid); story and true-crime Shorts 30-50 s,
  a single fact 13-18 s (EasyViral). Our band per channel is in shorts.yaml `length_s`.
- Something changes on screen every 1-2 s; the topic is readable on mute in 3-7 words; captions are expected.
- The best winners in our niches: Market Power (economics) got 2.8M and 1.8M views with pop-culture Shorts whose
  long versions got about 3,000; MrBallen keeps the twist to the end and runs a separate Shorts feed; "Mysteries of the
  Universe" (space) wins with everyday "why" questions ("Why astronauts don't exit immediately", 485k) and one look;
  Knowledgia and History Matters (history/maps) win with "why is X like this" and animated maps; podcast channels cut
  about 6 clips per episode and link each to the episode (vidIQ Podcasts).
- **Our own measurement wins over vendor ranges** (Research mode `shorts`, 2026-11-25, 612 Shorts of 17 rival
  channels): in both live niches the 2-3 minute Shorts had the best outlier score (economics 121-180 s: 1.21x the
  channel median; stories: 1.15x), 36-50 s the worst. MrBallen's top Shorts run 170-180 s with 2-8M views. So the
  length bands are economics 30-120 s and Minute Zero 45-170 s, re-measured every month.
- Hashtags cost about 10% of views on Shorts (Metricool): one topic tag only.
- Shorts are posted most at 2-6 pm US time; consistency matters more than the hour.

The benchmark is refreshed monthly per channel (Research workflow, mode `shorts`): channels, Shorts per week, share of
uploads, median views, the length band that wins, title patterns of winners, and the measured cut rate, shot length
and loudness of the top 8 outliers. Read it before writing Shorts.

## 2. Pipeline

| # | Stage | Where | Output | Gate |
|---|---|---|---|---|
| S-1 | Shorts benchmark (monthly) | Research workflow, mode `shorts`, channel `<ch>` | `research/shorts/<ch>/report.md` | - |
| S-2 | Pick the moment: a proven long video (`shorts.py candidates <ch> <id>`) or a standalone idea (Research mode `shortstopic`) | writer | - | S0 |
| S-3 | `shorts.py new <ch> <slug> --parent <id>`: folder with the least recently used format and hook, a fresh look, the parent's sources and assets | writer | `videos/<ch>/shorts/NNN-slug/` | - |
| S-4 | Script (section 3), shots.json (section 4), publish.json | writer | script.md, shots.json, short.json, publish.json | - |
| S-5 | **Owner gate:** the Short scripts of a long video, shown with the long video's script approval | project chat | - | human |
| S-6 | **Produce short**: voice (1 Gemini request), music pick, assets, plan gates, render, mix, render gates, sheet, upload gates | Actions | release with the Short and `sheet-01.jpg` | S0-S10, SR1-SR7, SU1-SU12 |
| S-7 | Visual review (every shot pass; hook, pace, captions, real look, sound, loop >= 8) | reviewer | `review/visual.json` | F-shots, F-scores |
| S-8 | **Owner gate:** the owner watches the Short | project chat | `review/visual.json` `owner.video` | F-owner |
| S-9 | **Publish video** with the Short folder and `schedule: auto` (the Shorts slot of shorts.yaml), after the long video is public | Actions | `published.json` | SU9, SU10 |
| S-10 | Studio: Related video = the long video (desktop only), checks clear, pin a question | owner | `published.json` manual | - |
| S-11 | 48 h and 7 d: viewed vs swiped, APV, subscribers, clicks to the long video, into the next month's benchmark | Channel review | lessons | - |

Shorts per long video: 1-3 strong moments, inside the channel's monthly cap (SU10). The long video goes first; its
Shorts follow on the Shorts slots of the next days, each linking it.

## 3. Script rules

- One idea, one payoff. The Short shows the result; the long video keeps the method (AIR: "show the result, withhold
  the method").
- First sentence <= 14 words with the number, name or conflict. No greeting, no "did you know", no "in this video"
  (S2d). The voice starts at once (S2a).
- Beats from the format in shorts.yaml (hook, turn, build, payoff, loop). A turn or a new picture every 1-2 s.
- 145-215 words a minute (S7). Shorts read a little faster than the long film; the channel's voice stays the same
  (one voice per channel), only the delivery line changes (shorts.yaml `voice.style`).
- The last line runs back into the first, so the replay feels seamless (short.json `loop`, S6b).
- No "subscribe", "like", "comment below" (S6d). The related-video link and the payoff do the work.
- Every number is sourced (G5); numbers spoken in words are shown as figures in the captions (S4c, `captions.map`).
- Standalone Shorts (pop-culture economics, everyday space "why") need a researched idea: shortstopic >= 70 (S0).

## 4. Edit rules (Short composition)

- 1080x1920, 30 fps. Real pictures (photo, clip, 3D, map) fill the whole frame, cropped around `props.vx` (0-1);
  graphics (numbers, documents, charts, quotes, logos) sit large in the upper middle on the channel ink. Every long-form
  shot kind works; a shot can force `frame: "cover" | "card"` and `zoom`.
- Safe zones: top 220 px, right 140 px, bottom 420 px are covered by YouTube's buttons and title. The hook line sits at
  230 px, captions at 1250 px (65%).
- Hook line (`shots.json hook.text`, 2-7 words, first 2.6 s): the topic on mute, not the same words as the title (SU3b).
- Captions are built from the voice timings: 1-3 words per card, channel font, heavy, ink stroke, numbers and
  `captions.hi` words in the accent colour. No emoji, no bounce, no karaoke colours (the TikTok template looks AI-made).
- Pace: median shot 0.9-2.6 s, none over 4 s (3D, map, chart 5.5 s), first change <= 1.6 s, >= 4 shot types, measured
  change rate >= 25 per minute (S3, SR7).
- Real look: photo, clip, 3D and map >= the channel's `real_share` of runtime; text-only cards <= 20% (S5). Find before
  generate (docs/10 section 4); no AI images of real people or events, ever.
- Ending: no end card, no logo at the end, <= 0.6 s after the last word, last shot <= 3 s (S6). The last shot may
  return to the first picture: that is the loop, the only allowed repeat (S10a).
- Sound: the long-form rules apply (G6e, G11, G14, R8, R10): serious songs only, music under the voice, effects
  subtle and never the same take within 20 s (S10b). Music arc of a Short: hook, then a peak that lifts at least 1 LU
  over it (R8d Short variant; Short levels hook -21, peak -18 LU under the voice); effects 1.5 dB lower than long-form. Song not used by the channel's last 3 Shorts (S8c).
- Channel signature carries over: Minute Zero Shorts show the story clock from the first 3 s (S9a) and use the case's
  3D set when the long video has one (S9b), with a vertical camera.
- Look: shots.json `look` changes >= half the slots from the previous Short (S8d; shorts.py picks one); the first four
  shot types differ from the previous Short (S8e).

## 5. Per-channel playbooks

Each channel's `shorts.yaml` holds the benchmark list, formats with beats, hook types, length band, real-picture
share, cadence and slots, voice line, hashtag and playlist. Summary:

| Channel | Formats (rotate, never twice in a row) | Length | Cadence | Benchmark Shorts channels (measured monthly) |
|---|---|---|---|---|
| Priced In | one-number, price-why, versus, collapse, pop-economics | 30-120 s | 4-8 / month, <= 50% of uploads; Mon/Wed 20:00, Sun 19:00 UTC | How Money Works, Magnates, Modern MBA, Business Casual, Logically Answered, Company Man, Economics Explained, CNBC Make It, CNBC, WSJ, Business Insider, Market Power |
| Minute Zero | last-minute (clock countdown), one-detail, walkthrough (3D), open-question | 45-170 s | 3-6 / month, <= 55%; Tue/Sun 21:00 UTC | MrBallen (+ Shorts feed), Nexpo, Fern, Plainly Difficult, Barely Sociable, LEMMiNO, Coffeehouse Crime, Bedtime Stories, JCS |
| History and maps (to launch) | border-change, why-here, empire-minute, what-if | 25-55 s | 4-8 / month | History Matters, Knowledgia, Kings and Generals, EmperorTigerstar, Mapmen, RealLifeLore, Armchair Historian, Epic History |
| Tech podcast (to launch) | clip (best 30-45 s exchange, 6 cut, 2 strongest posted), myth, in-60 | 25-55 s | 6-10 / month | Fireship, MKBHD, Mrwhosetheboss, Cleo Abram, Lex Clips, ColdFusion, The Verge |
| Space and physics (to launch) | everyday-why, scale (3D), what-if-space | 25-50 s | 4-8 / month (science gains least from Shorts) | StarTalk, Kurzgesagt, Astrum, NASA, Cool Worlds, Dr Becky |

A new channel: copy its template to `channels/<name>/shorts.yaml`, run Research mode `shorts` once, and fix any
benchmark handle the report lists as not found.

## 6. Upload rules (gates SU1-SU12)

- Title 15-60 characters, main keyword word in it, no "!", no shouting, not a copy of the hook line, <= 50% of words
  shared with the last 10 Shorts (template-title risk).
- Description: 1-2 sentences with the keyword in the first 150 characters, "Full story: <long video>", sources,
  credits, 1-2 hashtags (one topic tag). Captions file uploaded. Made for kids: no. Altered content decided.
- No custom thumbnail: the first frame is the cover in the feed, so the first frame is never black (SR4).
- Released only after the long video it links is public or scheduled (SU9), at the Shorts slot, never on a long-video
  day, inside the monthly cap and share (SU10). Studio: Related video set to the long video (desktop), checks clear.
- Playlist: the channel's Shorts playlist (seo.yaml `playlists`).

## 7. Review and owner

The reviewer looks at `build/review/sheet-01.jpg` (every shot, vertical) and the Short itself, and scores hook, pace,
captions, real look, sound and loop. Any axis under 8 or any failed shot is fixed and rendered again. Then the owner
watches it; his approval is recorded in `review/visual.json` `owner.video` in his words (docs/10 stage 11).

## 8. Learning loop

After 48 h and 7 days per Short: viewed vs swiped away, average percentage viewed, subscribers gained, clicks to the
long video. A format that stays under the channel median for three Shorts is paused in shorts.yaml; a format that
beats it twice gets more slots. The monthly benchmark updates the length band and hook types.
