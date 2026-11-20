# 15. Channel portfolio (5 channels) and the high-potential rule

Decided 2026-11-18. The owner wants five channels running at the same time, every one of them in a niche with
high view potential, not a niche picked because it is easy to fill.

## 1. The high-potential rule (all channels)

Video 001 (QVC) passed topic research at 65/100 with a median of only 227k views for the top 10 videos on the topic.
That is a "fine" topic, not a big one. From now on:

| Level | Gate | Rule | Where |
|---|---|---|---|
| Channel | N1 | at least 2/3 of the niche's seed topics have a median top-10 of 300k+ views (last 2 years) | `research.py niche`, `research/niches/<name>/report.md` |
| Channel | N2 | at least 5 channels under 500k subscribers have a 500k+ video in the niche (a new channel can win) | same |
| Channel | N3 | RPM low end at least $5 | `channels/candidates/<name>.yaml` `rpm_usd` |
| Topic | high potential | median top-10 views >= 300k **and** at least 3 small-channel wins | `research.py topic`, `data.json score.high_potential` |
| Topic | score | at least 75/100 (was 65) | same |
| Video | G9 | the edit is blocked unless the topic has high potential | `gates.py plan` |

A niche that fails N1-N3 does not get a channel. A topic that fails the bar is not produced, whatever its score.

## 2. The five channels (revised 2026-11-18 with the owner)

Rule: no two channels share an audience. Heists, unsolved cases, disasters and frauds share one audience (people
who watch "what really happened" stories), so they are one channel, not four.

| # | Channel | Format | RPM (US, directional) | Why it can be big |
|---|---|---|---|---|
| 1 | **Priced In** (live) | economics and business stories with real data | $10-28 | finance/business has the highest RPM and the highest outlier rate (16.7%) |
| 2 | **True stories, minute by minute** (owner's idea) | heists, unsolved cases, disasters and frauds, minute by minute, with 3D reconstructions | $5-12 | true crime and unsolved mysteries have the second-highest outlier rate (12.5%); four topic pools never run dry |
| 3 | **Tech and AI stories** (rebuild Tech Arena) | how tech and AI companies won and lost, how the technology works | $8-20 | AI has a 10% outlier rate; tech RPM is high |
| 4 | **Space and science** | black holes, scale of the universe, what-if scenarios, new discoveries, in 3D | $5-11 | evergreen, huge views, a different audience from the other four |
| 5 | **History and maps** | rise and fall of empires, lost cities, why a city exists where it does, with animated maps | $6-14 | evergreen; takes the owner's geography idea and gives it story and RPM |

Tested and expected to fail: city guides (`channels/candidates/cities.yaml`). Travel RPM is low ($3-10) and
on-camera travel vloggers win that search; a faceless stock-footage city guide has no edge. The niche run decides.
Rejected: espionage (owner safety), news (low RPM, fast decay), kids, gaming, AI-generated fiction.

Status: channel 2 launched 2026-11-18 as **Minute Zero** (`channels/stories/`, docs/16).
Revised 2026-11-20: channel 3 is History and maps, channel 4 is a two-host tech podcast (replaces "Tech and AI
stories"), channel 5 is Space and physics. Build path and voices in docs/19.

Each candidate lives in `channels/candidates/<name>.yaml` until it passes, then becomes `channels/<name>/` with
channel.yaml, seo.yaml, competitors.yaml and manual-checks.yaml, and runs the docs/10 system.

## 2a. Voices (free, commercial)

Decided 2026-11-18 with the owner, after listening to the samples in `research/voice-samples/`:

- Kokoro-82M: rejected (sounds synthetic).
- **Gemini TTS is the main voice** (`gemini-2.5-flash-preview-tts`, free tier, key in the `GEMINI_API_KEY` secret from
  a separate Google account). The pro TTS model has no free quota. The free tier allows about 15 requests a day and
  `generate.py` makes one request per script section (8 for video 001), so about one video a day per key. Section
  audio is cached in `C:\yt-cache\voice`, so a failed run does not spend the quota twice. Gemini returns no word
  timings: faster-whisper (`small.en`) transcribes each section and the script words are aligned to it.
- Fallback when the quota is out: Chatterbox (MIT) cloned from the channel's own Gemini sample, so the character
  stays the same. Not built yet.
- ElevenLabs free is non-commercial: never on a monetized video.
- Never mix two voices inside one video.

| Channel | Gemini voice |
|---|---|
| Priced In | Kore (owner's pick) |
| True stories | Charon |
| Tech and AI | Orus |
| Space and science | Iapetus |
| History and maps | Algenib |

## 2b. Account separation (owner is in Iran)

One Google account for every channel puts every channel at risk at once. Each channel gets its own:

- Google account (own email, own recovery phone, 2-step verification), never a brand account under one login.
- Google Cloud project and OAuth client, so the API quota (10,000 units a day) is per channel and nothing links
  the accounts in the API console.
- secrets in GitHub: `YOUTUBE_CLIENT_ID_<CHANNEL>`, `YOUTUBE_CLIENT_SECRET_<CHANNEL>`, `YOUTUBE_REFRESH_TOKEN_<CHANNEL>`
  (`<CHANNEL>` = the `channels/` folder name, e.g. `STORIES`). Priced In keeps the unsuffixed names. Publish video,
  Channel setup and Channel review pick them by channel, and `upload.py` checks the token's channel id first.
- Always signed in from the same stable non-Iranian IP (fixed VPN server), never from an Iranian IP.

Limits: YouTube may still end related channels if one is terminated for a policy breach, and one AdSense
account (one per person) links them for payment. So the real protection is no strikes: every gate stays on.

## 3. Rules that keep five channels safe

- Each channel's design system lives in `pipeline/render/src/film/tokens.ts` and is chosen by `theme` in its
  channel.yaml (ledger = Priced In, casefile = Minute Zero).
- YouTube's inauthentic-content policy (2026) targets mass-produced, templated videos with no human creative
  input, and enforcement is per channel over the last uploads. Every channel gets its own visual system, voice,
  music palette and thumbnail style. No shared template across channels.
- Every video still passes the owner gates (topic, script, watch) and the full gate set. Volume never skips a gate.
- Real events are never shown with AI-generated imagery of real people (G4). 3D reconstructions show places,
  routes, machines and timelines, are labelled "reconstruction", and use YouTube's altered-content disclosure
  when they could be mistaken for real footage.
- Start cadence: 1 long video per week per channel, launches staggered about one week apart so the reviewer and
  the runner are never flooded.

## 4. Capacity

| Resource | Need at 5 channels x 1 video/week | Today |
|---|---|---|
| Voice (Gemini TTS) | about 8-10 requests per video | free tier, about 15 requests a day per key |
| Render | about 20 x 20 min a month | one Windows PC, fine |
| Upload | 20 x about 500 MB a month | 0.2 Mbit/s uplink, about 5 h per video: the bottleneck |
| YouTube API quota | about 2,100 units per upload (video, thumbnail, captions), plus research | 10,000 a day per Google Cloud project |
| 3D | Blender (free) on the runner, CC0 models (Poly Haven, Sketchfab CC) | not built yet |

## 5. Paid accounts

| Service | Plan | Price | When |
|---|---|---|---|
| ElevenLabs | not needed: Gemini TTS free tier | $0 | only if the owner wants a cloned voice later |
| Storyblocks | Unlimited All Access (monetized channels) | $30/month billed yearly | when the true-stories channel starts (Pixabay and Pexels have little for it) |
| Epidemic Sound | Creator tier, every channel linked for Content ID | check live price | optional; incompetech CC BY is enough at launch |
| Blender, Poly Haven | free | $0 | channels 2 and 4 |

Sources: OutlierKit trending niches report (August 2026), Fluxnote RPM by niche 2026, BigVU ElevenLabs pricing
2026, Activepieces Storyblocks pricing (November 2026), The Next Web on the 2026 inauthentic-content crackdown.
