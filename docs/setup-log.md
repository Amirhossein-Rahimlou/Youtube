# Setup log

Every manual step taken to build this system, in order. Repeat these to rebuild.

## 2026-11-15

1. **ElevenLabs account** created by the owner. API key not yet stored.
2. **YouTube channel** created by the owner for the economics niche.
3. **GitHub repository** `youtube` created (private, empty).
4. **Google Drive** connected to the assistant. Folders created:
   - `YouTube Automation/`
     - `economics/` one subfolder per video, named `<id>-<slug>`
     - `brand-assets/` logo, banner, fonts, intro/outro
5. **Repository scaffold** pushed: README, architecture doc, channel config, layout.

6. **Channel decisions** recorded in `docs/01-channel-decisions.md`: name Priced In, voice Brian.
7. **Google Cloud guide** written: `docs/02-google-cloud-youtube-api.md`.
8. **Privacy policy** Google Doc created in `brand-assets/` and shared by link. Needed to publish the OAuth app to production.
9. **OAuth branding** saved with home page, privacy link, authorized domains `youtube.com` and `google.com`.
10. **OAuth client** created (Web application, redirect URI `https://developers.google.com/oauthplayground`). Client JSON stored in Drive `YouTube Automation/credentials (private - do not share)/youtube-oauth-client.json`. That folder does not inherit sharing.
11. **ElevenLabs API key** created, restricted: Text to Speech Access, Voices Read, User Access.
12. **Secret check workflow** added: GitHub **Actions > Check secrets > Run workflow**. It prints the channel name and the Brian voice id, never secret values.
13. **Secret check passed** (2026-11-15): ElevenLabs free tier OK, voice Brian `nPczCjzI2devNBz1zQrb`, OAuth scopes OK, channel Priced In `@pricedinecono` found.
14. **Video 001 drafted** (QVC bankruptcy): `videos/economics/001-qvc-bankruptcy/` holds `script.md`, `sources.md`, `metadata.md`. Script is 1,262 words, about 8.5 minutes, 7,079 characters for ElevenLabs.
15. **Production pipeline** added:
    - `pipeline/voice/generate.py`: script.md to ElevenLabs voice-over with word timings (`build/narration.mp3`, `build/timeline.json`, `build/captions.srt`).
    - `pipeline/render/`: Remotion project. Reusable scene types (counter, bars, line, stat, quote, split, timeline, balance, cards, shrink, title). Each video describes its visuals in `scenes.json`; each scene starts on an anchor phrase from the narration.
    - `.github/workflows/produce-video.yml`: **Actions > Produce video > Run workflow**, input the video folder. Output: a pre-release under **Releases** with the MP4 and SRT.
    - Local test without audio: `cd pipeline/render && npm ci && node prepare.mjs ../../videos/<channel>/<id> --fake && npx remotion render src/index.ts Video out/test.mp4 --props=public/props.json --frames=0-299`.
16. **Channel SEO** added: `channels/economics/seo.yaml`, brand images in `channels/economics/brand/`, workflow **Channel setup**, guide `docs/03-channel-seo.md`.
17. **OAuth scope** `youtube.force-ssl` added to guide 02 step 8. The refresh token must be created again with it, and the `YOUTUBE_REFRESH_TOKEN` secret updated.
18. **Refresh token** recreated with `youtube.force-ssl`. **Channel setup** run passed (2026-11-15): banner, description, keywords, country and 5 playlists applied.
19. **Video 001 v1 rejected** in review: graphics only, too plain. Retention standard written: `docs/04-retention-standard.md`.
20. **Retention upgrade** to the pipeline:
    - `pipeline/footage/fetch.py`: b-roll from several sources, mixed per scene: 7 sources, listed in `docs/05-footage-sources.md`.
    - B-roll rotates every 4.5 seconds with Ken Burns motion; charts sit on blurred footage.
    - Chapter tags, larger captions, 18-second end screen.
    - Sound: generated whoosh/tick/hit effects (`make_sfx.sh`); music bed by Kevin MacLeod (CC BY 4.0) ducked under the voice; loudness normalized to -14 LUFS (`mix.sh`).
    - Credits for music and footage are written to `build/credits.md`; paste into the video description.

21. **Production system v2** (2026-11-16): docs/10, gates G0-G8, R1-R7, final gates, visual review loop.
22. **Self-hosted Windows runner** (2026-11-17): GitHub-hosted minutes blocked by billing. Every workflow runs on the
    owner's PC. Runbook: `docs/14-self-hosted-runner.md`.
23. **Channel checks** (2026-11-17): profile picture (C10) and phone verification (C13) confirmed by the owner in
    `channels/economics/manual-checks.yaml`.
24. **Thumbnail standard** (2026-11-17): `docs/13`, Thumb engine, gate T1-T12, 3 variants, **Thumbnail** workflow.
25. **Video 001 uploaded private** (2026-11-18): `https://youtu.be/oXLwpetTeK8`, captions and thumbnail set. An empty
    entry from a timed-out upload was deleted with **Clean up uploads** after the owner asked.

26. **Voice: Gemini TTS** (2026-11-18): the owner rejected Kokoro-82M and ElevenLabs is too expensive. Samples of
    Kokoro, Chatterbox (plain and 6 cloned characters) and Gemini are in `research/voice-samples/` (**Voice samples**
    workflow). Gemini TTS (`gemini-2.5-flash-preview-tts`, free tier) is the main voice; secret `GEMINI_API_KEY` comes
    from a separate Google account. One voice per channel (docs/15 2a). **Runner disk** workflow reports and cleans
    the runner's C: drive (11 GB free after the cleanup).
27. **Video 001 stays as uploaded** (2026-11-18): the owner decided not to re-voice it. It stays private, voiced on the
    ElevenLabs free plan (non-commercial), so it must not be monetized.

28. **Channel 2: Minute Zero** (2026-11-18): true stories minute by minute, `channels/stories/`, docs/16. Own design
    system "Case File" (render `theme`), story clock (gate G10), floor-plan and map-route reconstructions, brand files.
    Per-channel YouTube secrets `YOUTUBE_*_STORIES`; `upload.py` checks the account before upload. Owner must create
    the Google account, channel, Cloud project and secrets (docs/16 "Launch status") before any upload.

29. **Upload standard** (2026-11-20, docs/21): every field and setting of an upload is set by code and checked by
    gates U1-U22 (`pipeline/publish/metadata.py`); description rebuilt by `describe.py` (keyword hook, chapters,
    watch-next, subscribe, sources, credits that always fit 5,000 bytes, 2-3 hashtags, overflow to the pinned
    comment). `upload.py` adds licence, altered-content flag, playlist, notify, optional schedule. New workflow
    **Go live** releases at the channel slot (`seo.yaml upload.slots_utc`) after the Studio checklist
    (`build/upload-checklist.md`) is ticked. Owner one-time step: Studio upload defaults (C15).

## 2026-11-25: Shorts system (docs/22)

- Research on Shorts in every niche (ranking signals, length, cadence, RPM, YouTube's 2027 Shorts revenue rule,
  inauthentic-content policy, winners per niche) written into docs/22.
- Vertical `Short` composition (1080x1920) that reuses every shot kind, with word captions, hook line and story clock.
- `prepare_film.mjs` short mode, `pipeline/shorts/shorts.py` planner, `pipeline/review/short_gates.py` (S, SR, SU and
  final gates), Research modes `shorts` and `shortstopic`, workflow Produce short; Publish video uploads Shorts.
- Channel playbooks: channels/economics/shorts.yaml, channels/stories/shorts.yaml, templates for channels 3-5.
- Sample Short videos/economics/shorts/001-costco-hot-dog (from 003): test render with placeholder voice and images passed
  every plan gate except the ones that need the runner (licences, music pick, sound takes) and render gates SR1-SR7.
  Next: Produce short on the runner (real Gemini voice and assets), then review.

## Next

- Video 002 (Priced In): topic research (Costco, Nvidia, Intel, Boeing, Temu), owner picks a topic, then docs/10.
- Minute Zero 001 (Gardner heist): asset picks, edit, voice, render, review; upload after the owner's account steps.
- Chatterbox fallback cloned from each channel's Gemini voice, for days when the Gemini quota is out.
