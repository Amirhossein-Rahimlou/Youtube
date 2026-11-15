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
    - `pipeline/footage/fetch.py`: b-roll from several sources, mixed per scene: Pixabay videos (secret `PIXABAY_API_KEY`, free key on https://pixabay.com/api/docs/ after login), Pexels videos (secret `PEXELS_API_KEY`; new keys paused as of 2026-11-15), and Wikimedia Commons photos of real people, companies and places (no key, `wiki` queries in `scenes.json`).
    - B-roll rotates every 4.5 seconds with Ken Burns motion; charts sit on blurred footage.
    - Chapter tags, larger captions, 18-second end screen.
    - Sound: generated whoosh/tick/hit effects (`make_sfx.sh`); music bed by Kevin MacLeod (CC BY 4.0) ducked under the voice; loudness normalized to -14 LUFS (`mix.sh`).
    - Credits for music and footage are written to `build/credits.md`; paste into the video description.

## Next

- Add `PIXABAY_API_KEY` secret, run **Produce video** for 001, review v2.
- Upgrade ElevenLabs to a paid plan (commercial license) before public upload.
- Upload stage, only after the owner approves the whole video.
