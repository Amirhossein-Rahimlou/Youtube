# 12. Channel standards and the learning loop

Every channel in this repo is held to the same tick boxes. `pipeline/learn/audit.py` checks them through the
YouTube Data API (workflow **Channel review**, every Monday and on demand) and writes `research/channel/audit.md`.
Checks the API cannot read are "manual": the owner ticks them in `channels/<channel>/manual-checks.yaml`.

## 1. Channel (C)

| Id | Standard | Why |
|----|----------|-----|
| C1 | Name and @handle set | discoverability, brand |
| C2 | Description 300-1000 chars, two niche keywords in the first 150 | the first 150 chars show in search |
| C3 | >= 5 channel keywords | topic signals |
| C4 | Country and default language set | correct audience and ad market (US first for RPM) |
| C5 | Banner uploaded | trust on the channel page |
| C6 | Channel not made for kids | kids content gets no personalised ads |
| C7 | Trailer for new visitors (once there is a public video) | converts channel-page visits |
| C8 | >= 3 themed playlists (from 6 public videos) | session time, binge paths |
| C9 | Upload cadence: `schedule.long_per_week` x 4 in the last 28 days | the algorithm rewards consistency |
| C10-C14 | Manual: brand-mark avatar, links, watermark, phone verified, AdSense / YPP | thumbnails, length, money |

## 2. Every uploaded video (V)

| Id | Standard |
|----|----------|
| V1 | Custom thumbnail that passed the thumbnail gate (docs/13: 3 variants, T1-T12) |
| V2 | Title <= 70 chars and <= 10 words (benchmark outliers: median 7 words, 40% start with Why/How) |
| V3 | Description with chapters from 0:00 (built from the rendered plan) and a sources list |
| V4 | Tags set |
| V5 | Captions track uploaded (the SRT; never burned in) |
| V6 | Not made for kids |
| V7 | Long-form >= 8:00 (mid-roll ads) |
| V8 | Default language set |
| V9 | In a playlist (once playlists exist) |
| V10 | Upload gates U1-U22 passed (docs/21): keyword early in title and description, 2-3 hashtags, sources, credits |
| V11 | Released at the channel slot through Go live; end screen, cards and Test & Compare set |
| V12 | Pinned comment posted and pinned |

## 3. Performance targets (from analytics, `pipeline/learn/learn.py`)

| Metric | Target | If missed, the lesson is about |
|--------|--------|--------------------------------|
| Thumbnail CTR | >= 4% | packaging: thumbnail concept, title formula, Test & Compare |
| 30-second hold | >= 70% | the hook |
| Average view percentage | >= 40% | pacing, beat order, re-hooks |
| Subscribers per 1,000 views | >= 3 | conversion: next-video promise, end screen |

The retention curve of each video is split into its steepest drops and its rewatch spikes. Each point is
mapped to the shot that was on screen (through `published.json` and the committed `build/review/plan.json`),
so a lesson names a beat and a shot kind, not a feeling.

## 4. The loop

1. Publish (private first, workflow **Publish video**) writes `videos/<channel>/<id>/published.json`.
2. **Channel review** runs every Monday: audit + learn over the last 5 public videos. Output:
   `research/channel/learn.md` with lessons `L1..Ln`.
3. The next video answers every lesson in its own `lessons.md` (what changes in the script or edit).
4. Plan gate **G0** rejects the edit if the learning report is older than 14 days or a lesson is unanswered.
   The **Produce video** workflow refreshes the report before the gate.
5. New standards that come out of lessons are added here and to the gates, so the system itself improves.
