# 21. Upload standard (every video, every channel)

The upload is where a finished video wins or loses its first 48 hours. YouTube decides how far to push a new video
from how often people click it (title + thumbnail), how long they stay, and whether they keep watching after it.
Search and suggested traffic read the title, description, captions and chapters. This file sets every field and
setting we control, the gates that check them (U1-U22), and the release routine.

Code: `pipeline/publish/describe.py` (description + pinned comment), `metadata.py` (gates + the exact metadata),
`upload.py` (private upload, captions, thumbnail, playlist, optional schedule), `golive.py` (release + comment).
Workflows: **Produce video** (gates as a warning), **Publish video** (gates block), **Go live**.
Channel settings: the `upload:` block in `channels/<ch>/seo.yaml`. Per video: `publish.json`.

Sources for the platform limits: YouTube Data API `videos` resource (title 100 chars, description 5,000 bytes,
no `<` `>`, tags 500 chars counted with quotes and commas, `containsSyntheticMedia`, `publishAt`), YouTube Help
"Video chapters" (first 0:00, >= 3, each >= 10 s) and "Hashtags" (3 shown above the title, > 60 voids all).

## 1. publish.json fields (all required unless marked)

| Field | Rule |
|---|---|
| `title` | U1-U4 below |
| `title_tests` | 2 alternatives for Test & Compare (U5) |
| `keyword` | the exact phrase people search, taken from `research/topics/<slug>` queries or the top-10 titles |
| `intro` | first 1-2 sentences = hook + keyword (shows in search and above "...more") |
| `cold_open` | label of chapter 0:00 |
| `tags` | U14 |
| `hashtags` | one topic hashtag (the channel adds its 2) |
| `playlist` | a playlist title from seo.yaml (default: `upload.default_playlist`) |
| `next_video` | (warn) URL of our best related video; `playlist_url` for the first videos |
| `altered_content` | `{value, reason}`: section 5 |
| `pinned_question` | (warn) one open question viewers can answer |
| `disclaimer` | channel wording (U13) |
| `localizations` | (optional) `{"es": {"title", "description"}}` once dubbing starts |

## 2. Title (U1-U5)

- **U1** 30-70 characters; aim 45-60 so nothing is cut on mobile or in search. **U1b** <= 10 words.
- **U2/U2b** the main word of `keyword` (company, person, event) in the first 45 characters. People scan the
  first 3-4 words.
- **U3** no `< > # |`, no emoji, no `!`, no shouting words (all-caps of 6+ letters; acronyms such as QVC, NVDA
  are fine), no clickbait phrases ("you won't believe", "shocking", "gone wrong"...). The promise must be paid off
  in the video (inauthentic/misleading-metadata policy).
- **U4** our own angle: <= 60% of the title's words shared with any top-10 title for the topic.
- **U5** two alternative titles, also valid, for Test & Compare.
- The title and the thumbnail text say different things (docs/13 T3). Title = why, thumbnail = what is at stake.
- Formulas that work in our niches (benchmark docs/11): "Why X ...", "How X ...", number + outcome
  ("$14B to Bankrupt"), contrast ("X Lost Y. Then Z."), open question. Specific numbers beat adjectives.
- Never change the title in the first 48 hours; after that only through section 7.

## 3. Description (U6-U13)

Built by `describe.py` from publish.json, the rendered plan, sources.md and credits.md, in this order:

1. **Hook** (U7, U7b): the keyword inside the first 150 characters, written as a sentence that makes people
   want to watch. No "In this video", no greeting, no link there.
2. Summary paragraph (the question the video answers).
3. **Chapters** (U8): from the rendered plan; first `0:00`, >= 3, ascending, each >= 10 s, labels <= 50
   characters, readable as a table of contents (they also show as key moments in Google search).
4. **Watch next** (U11b): `▶ Watch next:` our best related video, or the series playlist.
5. **Subscribe** (U11): the channel line with `?sub_confirmation=1`.
6. **Sources** (U9): >= 3 links in the description; the full list moves to the pinned comment if space runs out.
7. **Credits** (U10, U10b): every licensed asset's author and licence, and the music licence line. CC BY needs
   attribution: never dropped. If space runs out the credits are compacted, then grouped by licence, and the full
   lines go into the pinned comment.
8. **Disclaimer** (U13): economics `not financial advice`; stories `theories` labelled as theories.
9. **Hashtags** (U12): exactly 2-3 at the end (topic first, then the channel's), none in the title. All three
   show above the title; more dilute it; over 60 voids them all.

Size (U6): <= 5,000 **bytes** (emoji and non-Latin letters count 2-4 bytes), no `<` `>`.

## 4. Tags (U14)

8-15 tags, unique, <= 450 of the 500 limit (YouTube wraps a tag with a space in quotes and counts commas). First
tag = `keyword` exactly (U14b). Then: exact variants and misspellings people search, the subject's names, the
broad category ("business explained"), the channel name. Never another channel's name unless it is the subject
of the video (U14c). Tags weigh little; they help mostly with misspellings.

## 5. Settings (sent by upload.py; U15-U19)

| Setting | Value | Why |
|---|---|---|
| Privacy | private at upload | HD processing and the copyright check finish before anyone sees it |
| Category (U15) | seo.yaml `upload.category_id` (27 Education for both channels) | matches the content; advertiser fit |
| Language | `defaultLanguage` and `defaultAudioLanguage` = en | search and caption language, correct ad market |
| Made for kids | false (and channel-level false) | kids videos lose personalised ads, comments and notifications |
| Licence | Standard YouTube License | Creative Commons would let anyone reuse our edit |
| Embeddable, public stats | true, true | embeds on sites and Reddit bring external traffic |
| Altered content (U16) | `altered_content.value` | true when a realistic scene could be taken for real footage of a real person, place or event (detailed 3D reconstructions, AI scenes). Charts, maps, kinetic text and clearly stylised plans = false. The label only shows in the expanded description for these topics; hiding it risks removal |
| Notify subscribers | true | the first hour's audience is the subscribers |
| Recording date | upload date | metadata completeness |
| Captions (U21) | our SRT, English, not draft; must cover the whole video | captions are indexed; auto-captions mis-spell names |
| Thumbnail (U20) | the owner-picked variant, 1280x720, < 2 MB | API limit 2 MB |
| Playlist (U17) | `playlist` | binge path; playlists rank in search |
| Paid promotion | none | we have no sponsors; must be ticked in Studio if that ever changes |

## 6. Release routine (Go live)

1. **Publish video** uploads private (gates F-*, G4d for public, U1-U22). `published.json` gets `manual` ticks.
2. The owner (or Claude with the owner's screen) does the Studio steps in `build/upload-checklist.md`:
   copyright + ad-suitability **Checks** clear, **end screen** (best-for-viewer + subscribe, last 15-20 s),
   **cards** (1-2 at re-hook points, never in the first 30 s), **Test & Compare** with the 3 thumbnails and
   the title alternatives, and the one-time settings (automatic chapters off, featured places off, automatic
   concepts off, Shorts remixing on, comments held for review). Tick each in `published.json` `manual`.
3. **Go live** (`mode=dry-run` first, then `release`): needs F-owner, G4d (commercial voice), HD processed, the
   starred Studio ticks and U1-U22. It re-sends the metadata (videos uploaded before a rule existed get the current
   standard), then schedules `publishAt` at the channel's next slot (`seo.yaml upload.slots_utc`, >= 2 h away)
   or publishes now. Releasing a scheduled video is the same as a premiere without the waiting room: it lands
   in feeds at the slot.
4. After release: **Go live** `mode=comment` posts the pinned comment (question + full sources and credits);
   pin it in Studio. Reply to the first comments in the first hour (heart + short answer); comments in the first
   hour lift the video in suggested.
5. Once Shorts exist: each Short of the video links it as "Related video".

Slots now (UTC): Priced In Tue and Fri 18:00 (13:00 ET, 21:30 Tehran); Minute Zero Thu 20:00 and Sat 17:00.
Same slot every week: subscribers learn the rhythm. When Analytics shows "When your viewers are on YouTube",
move the slot to 2-3 hours before the channel's own peak.

### 6b. Release timing gate U23 (owner request 2026-11-25)

All times are US Eastern (ET), the audience we sell to. Slots live in `seo.yaml upload.slots_et` and are DST-safe
(`pipeline/publish/timing.py`). Go live `--when auto` takes the first slot that passes every check:

| Check | Rule |
|---|---|
| U23a | Release on a channel slot: Priced In Tue/Fri 13:00 ET, Minute Zero Thu 15:00 / Sun 10:00 ET |
| U23b | At least 2 h away (HD processing, copyright check) |
| U23c | Not a US low-attention holiday (Thanksgiving, Christmas Eve/Day, New Year's Eve/Day, July 4) |
| U23d | At least 48 h from any other release on the same channel |
| U23e | At least 3 h after the upload finished |

Why these slots: publish 2-4 h before the 17:00-21:00 ET evening peak (vidIQ, 40.2M US long-form uploads, 2026: the
hour itself moves 30-day views little, so the lead time and the day matter more). Business/finance does about 30%
better on weekdays than at weekends and Friday has the highest median views (AIR, 31,852 long-form videos, 2025).
Sunday 10:00 is the strongest single slot for general/story content (vidIQ, Buffer 1.8M videos). Once the channel's
Analytics shows "When your viewers are on YouTube", move the slots 2-3 h before that peak.

## 7. After release (with docs/12 section 3)

| Time | Check | Action |
|---|---|---|
| 1 h | views vs the channel's last 5 | none; reply to comments |
| 48 h | CTR with >= 1,000 impressions | CTR < 4%: Test & Compare winner if decided; else swap to the next thumbnail variant (`set_thumb.py`). One change at a time |
| 7 d | CTR still < 4% | change the title to a `title_tests` alternative; log it in published.json |
| 7 d | average view % < 40% or 30-s hold < 70% | lesson for the next video (G0); never re-upload |
| 28 d | top traffic sources and search terms | add the real search terms to the tags and the description's first lines |

Never delete and re-upload a public video to "reset" it: it loses its history and can look like spam.

## 8. Upload file

H.264 High, 1920x1080, 30 fps, yuv420p, AAC 48 kHz stereo, -14 LUFS, `+faststart`, CRF 20 capped at 8 Mbit/s
(Publish video). A 1440p upscale would get YouTube's better VP9 encode, but it doubles the file on our 0.2 Mbit/s
uplink, so it waits until the runner has a faster connection.

## 9. What no API can set (owner, once per channel)

Studio > Settings > Upload defaults: comments "hold potentially inappropriate", category, language, licence;
Studio > Settings > Channel > Advanced: no "made for kids"; end-screen template "Ours" saved after video 1.
Ticked in `channels/<ch>/manual-checks.yaml` as C15.
