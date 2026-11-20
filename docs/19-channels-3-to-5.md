# 19. Channels 3 to 5: build path

Decided with the owner on 2026-11-20. Run all five channels, then judge by results.

Status 2026-11-20: paused by the owner, who may create the channels in about a week. Names and handles are not
chosen yet; choose them then with the naming standard (docs/20, gate N4).

| # | Channel | Format | Voice (Gemini TTS) | Status |
|---|---|---|---|---|
| 1 | Priced In | economics and business, one narrator, real data | Kore | live |
| 2 | Minute Zero Files | true stories minute by minute, 3D | Iapetus | live |
| 3 | History and maps | empires, lost cities, borders, animated maps, one narrator | Algenib | to build |
| 4 | Tech podcast (two hosts) | technology talked through by two hosts; AI now, any tech later | two voices, auditioned | to build |
| 5 | Space and physics | black holes, time, scale, what-if; no biology | Charon (Iapetus is taken) | to build |

## Channel 4 scope (podcast)

- The channel is about technology, not only AI. AI is the hot topic now; the name and branding must not depend on it,
  so the channel survives when the AI boom cools.
- No overlap with Priced In: Priced In covers money and business (tech companies included, e.g. the Nvidia video),
  one narrator. The podcast covers how the technology works and what it changes, as a talk between two hosts.
- Voice: Gemini multi-speaker TTS (two speakers in one request, style tags for laughs, surprise, cut-ins). Short
  reactions ("right", "wait, really?") are mixed over the other speaker to sound like a real talk.
- Episodes 20-30 minutes (more mid-roll ad slots).
- Inauthentic-content risk: AI podcasts with a static image and a waveform are the 2026 crackdown target. Every episode
  shows real, changing visuals (charts, footage, source screenshots, two fixed animated host characters). The video
  description says the hosts are AI voices.

## Owner steps (each channel; same as docs/16 "Launch status and owner steps")

1. New Google account only for that channel (own email, recovery phone, 2-step verification), always from the fixed
   non-Iranian VPN IP. Create the YouTube channel with the name and handle from the channel's doc. Verify the phone.
2. New Google Cloud project in that account: enable YouTube Data API v3, OAuth client (Desktop), consent screen in
   production, refresh token as in docs/02.
3. Gemini API key from that account (free tier is per key, about 15 requests a day).
4. GitHub secrets, `<CHANNEL>` = folder name in capitals (`HISTORY`, `PODCAST`, `SPACE`):
   `YOUTUBE_CLIENT_ID_<CHANNEL>`, `YOUTUBE_CLIENT_SECRET_<CHANNEL>`, `YOUTUBE_REFRESH_TOKEN_<CHANNEL>`,
   `GEMINI_API_KEY_<CHANNEL>`.
5. Send the channel id. Then run Check secrets with that channel.

## Build steps (repo side, each channel)

1. `channels/<name>/`: channel.yaml (name, voice, theme, cadence), seo.yaml, competitors.yaml, manual-checks.yaml,
   upload-description.md.
2. Own design system in `pipeline/render/src/film/tokens.ts` (no shared template), music palette, thumbnail style.
3. Brand: logo, banner, watermark, privacy policy.
4. Niche gate N1-N3 (docs/15) and first topic research: run once the channel shell exists.
5. Channel-specific pipeline work:
   - History: animated map shots (borders over time, routes, city growth), built on the existing map `route` shot.
   - Podcast: multi-speaker voice in `generate.py`, two-track alignment, host characters and speaker-aware captions,
     long-form chapters.
   - Space: 3D scenes on the Minute Zero system (docs/18), scale and orbit shots; runner time shared with Minute Zero.
6. Channel setup workflow with the channel id, then video 001 through the full docs/10 system and every gate.

## Order

Owner steps for all three can start now. Launches are staggered about one week apart:
History first (mostly reuses the current pipeline), then the podcast (new voice pipeline), then Space (3D runner time).
