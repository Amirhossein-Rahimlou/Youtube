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

## 2. The five channels

| # | Channel | Format | RPM (US, directional) | Why it can be big |
|---|---|---|---|---|
| 1 | **Priced In** (live) | economics and business stories with real data | $10-28 | finance/business has the highest RPM and the highest outlier rate (16.7%) |
| 2 | **Heists and unsolved cases** (owner's pick) | real heists, escapes and unsolved cases, minute by minute, with 3D reconstructions of the place and route | $5-12 | true crime and unsolved mysteries have the second-highest outlier rate (12.5%); heists are advertiser-safer than violent crime |
| 3 | **Disasters minute by minute** | aviation, engineering and industrial disasters from the official reports, with 3D of what failed | $6-12 | evergreen, huge search demand, reuses the same 3D and timeline engine as channel 2 |
| 4 | **Tech and AI stories** (rebuild the existing Tech Arena channel) | how tech and AI companies won and lost, how the technology works | $8-20 | AI has a 10% outlier rate and tech RPM is the second highest |
| 5 | **Frauds and scams** | Ponzi schemes, corporate frauds and con artists, from the first lie to the collapse | $10-25 | story format of true crime with finance-level advertisers |

Backups if a candidate fails N1-N3: maps and geography explained, survival stories. Rejected: espionage (owner
safety), news (low RPM, fast decay), kids, gaming, AI-generated fiction.

Each candidate lives in `channels/candidates/<name>.yaml` until it passes, then becomes `channels/<name>/` with
channel.yaml, seo.yaml, competitors.yaml and manual-checks.yaml, and runs the docs/10 system.

## 3. Rules that keep five channels safe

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
| Voice (ElevenLabs) | about 300k characters a month (12-minute scripts) | free tier, non-commercial |
| Render | about 20 x 20 min a month | one Windows PC, fine |
| Upload | 20 x about 500 MB a month | 0.2 Mbit/s uplink, about 5 h per video: the bottleneck |
| YouTube API quota | about 2,100 units per upload (video, thumbnail, captions), plus research | 10,000 a day per Google Cloud project |
| 3D | Blender (free) on the runner, CC0 models (Poly Haven, Sketchfab CC) | not built yet |

## 5. Paid accounts

| Service | Plan | Price | When |
|---|---|---|---|
| ElevenLabs | Creator (100k characters, commercial) | $22/month | now: unblocks public upload and new voices |
| ElevenLabs | Pro (500k characters) | $99/month | when 3 or more channels are live |
| Storyblocks | Unlimited All Access (monetized channels) | $30/month billed yearly | when the heist and disaster channels start (Pixabay and Pexels have little for them) |
| Epidemic Sound | Creator tier, every channel linked for Content ID | check live price | optional; incompetech CC BY is enough at launch |
| Blender, Poly Haven | free | $0 | channel 2 and 3 |

Sources: OutlierKit trending niches report (August 2026), Fluxnote RPM by niche 2026, BigVU ElevenLabs pricing
2026, Activepieces Storyblocks pricing (November 2026), The Next Web on the 2026 inauthentic-content crackdown.
