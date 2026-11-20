# 16. Channel 2: Minute Zero (true stories, minute by minute)

Launched 2026-11-18 from `channels/candidates/stories.yaml` after the niche gate passed
(`research/niches/stories/report.md`: N1 6/6 seeds, N2 62 small channels, N3 $5-12 RPM, median of seed medians 3.78M).
Folder: `channels/stories/` (channel.yaml, seo.yaml, competitors.yaml, manual-checks.yaml, upload-description.md, brand/).

## Identity

| Item | Value | Why |
|---|---|---|
| Name | **Minute Zero Files** (YouTube refused "Minute Zero"; created 2026-11-20) | says the format (the clock starts at zero), short, not a person's name, works for heists, cases, disasters and frauds |
| Handle | `@Minute-Zero-Files` (2026-11-20) | matches the channel name |
| Promise | one true story a week, told minute by minute | the clock is the hook and the retention device |
| Voice | Gemini TTS **Charon** (docs/15 2a) | low, steady investigative tone |
| RPM points (topic score) | 7 | disasters/engineering 7, true crime 6 |
| Length | 12-18 min | category leaders run 20-35 min; we start shorter, then lengthen with retention data |

## Visual system "Case File" (`theme: casefile`)

Every channel has its own design system (docs/15 section 3). `channels/<channel>/channel.yaml` `theme` picks it;
`pipeline/render/theme.mjs` writes `src/film/theme.gen.ts` before each render or thumbnail run, and
`src/film/tokens.ts` holds both systems.

| | The Ledger (Priced In) | Case File (Minute Zero) |
|---|---|---|
| Stage | ink black | cold night blue-black `#0a0e13` |
| Paper | newsprint | manila case file |
| Signature | highlighter yellow | evidence-tape amber, police red for the moment it goes wrong |
| Display font | Fraunces serif, italic accents | Oswald condensed caps, no italics |
| Numbers / documents | JetBrains Mono | Courier Prime (typewriter) |
| Labels | Inter Tight | IBM Plex Sans |
| End card wordmark | PRICED *in* | MINUTE ZERO |

Signature devices, built for this channel and available to all:

- **Story clock** (`shots.json` `"clock": [{"at": "<anchor words>", "label": "1:24 AM", "sub": "March 18, 1990 · Boston"}]`):
  the time of the story types itself in at the top left and stays until the next stamp. Hidden on chapter cards and
  the end screen. Gate **G10** (casefile only): at least one stamp per 2 minutes of narration (minimum 3) and the
  first one inside 30 s.
- **Floor-plan reconstruction** (`kind: "plan"`): rooms in a 1600x820 plan space, `active` rooms light up with a
  motion-sensor pulse, `path` draws the route, `marks` pin objects. Always labelled "Reconstruction · not to scale".
- **Map routes** (`kind: "map"`, `route: [{lon, lat}, ...]`, `routeLabel`): flight paths, getaways, drifts, drawn
  frame by frame. Pins accept `{lon, lat, label}`; `focus` accepts any US state code.

Brand files: `channels/stories/brand/` (logo 800x800, banner 2560x1440, watermark 150x150), sources in `brand/src/*.html`
(rendered with Playwright, fonts from the render's `node_modules/@fontsource`).

## Content rules (on top of docs/10)

- Sources: official reports (FBI, NTSB, NASA, court records), the institution itself, major outlets. Every claim in `sources.md`.
- Theories are labelled as theories; named suspects only as named in official records; nobody uncharged is called guilty.
- No graphic images of bodies or injuries; advertiser-friendly wording (no gore detail).
- Reconstructions (plan, map, kinetic) are our own graphics of reported facts. Never AI images of real people or events.
- Asset edge: US federal works (FBI, NTSB, NASA, Coast Guard) are public domain, and photos of public-domain 2D art are
  public domain in the US. Prefer topics where those exist.

## Topic pipeline (first research, 2026-11-18, `research/topics/<slug>/report.md`)

| Topic | Median top-10 | Small wins | Subtotal (of 80) | High potential | Note |
|---|---|---|---|---|---|
| **gardner-museum-heist** | 1,868,522 | 12 | **77** | yes | video 001: PD paintings, documented 81-minute timeline, $10M reward still open |
| deepwater-horizon | 1,123,005 | 20 | 77 | yes | next: Coast Guard photos are public domain |
| db-cooper-hijacking | 1,700,194 | 25 | 62 | yes | crowded (4 big videos in 60 days); FBI files PD; retry later |
| challenger-disaster | 1,624,374 | 31 | 62 | yes | crowded right now; NASA PD |
| madoff-ponzi | 904,250 | 7 | 69 | yes | below 75 |

## Launch status and owner steps

Production runs without a YouTube channel; upload is blocked until the owner does these (docs/15 2b):

1. New Google account only for Minute Zero (own email, own recovery phone, 2-step verification), signed in from the
   fixed non-Iranian VPN IP. Create the YouTube channel "Minute Zero", handle per the table above. Verify the phone (C13).
2. New Google Cloud project in that account, enable YouTube Data API v3, OAuth client (Desktop), consent screen in
   production, then the refresh token as in docs/02.
3. GitHub secrets: `YOUTUBE_CLIENT_ID_STORIES`, `YOUTUBE_CLIENT_SECRET_STORIES`, `YOUTUBE_REFRESH_TOKEN_STORIES`.
   Publish video, Channel setup and Channel review pick `YOUTUBE_*_<CHANNEL>` for every channel except Priced In,
   and `upload.py` refuses to upload when the token's channel is not `channel_id` in channel.yaml.
4. Put the channel id in `channels/stories/channel.yaml` `channel_id`, then run **Channel setup** with `channel=stories`
   (description, keywords, banner, watermark, playlists).
