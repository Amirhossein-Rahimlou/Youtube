# 14. Self-hosted Windows runner

Since 2026-11-17 every workflow runs on the owner's Windows PC (`runs-on: [self-hosted, Windows]`), because the
GitHub-hosted minutes were blocked by billing. This page is the runbook to rebuild or fix it.

## Machine

| Item | Value |
|---|---|
| Runner | `DESKTOP-11T64IQ`, labels `self-hosted, Windows`, service started from the runner folder (`run.cmd`) |
| Shell | Git Bash for every `run:` step (`defaults.run.shell: bash`) |
| Python | `python` (not `python3`), packages installed per job with `pip install --user` |
| Node | installed on the PC (`npm install` per run); Remotion downloads its own Chrome Headless Shell |
| ffmpeg | `C:\ffmpeg\bin`, installed once by curl from the BtbN release and unzipped with `C:\Windows\System32\tar.exe` (node `fetch` fails on this network) |
| Asset cache | `C:\yt-cache` (`ASSET_CACHE`): prepared assets keyed by pick, start, seconds and media; a re-fetch takes about 2 min |
| Full renders | `C:\yt-out\<release tag>`: full-quality MP4, thumbnails, captions, description; the last 3 tags are kept |
| Upload copy | `C:\yt-out\<tag>\upload.mp4` (x264 CRF 20, max 8 Mbit/s) and `upload.mp4.session.json` (resumable session) |

## Rules every workflow follows

1. First step sets PATH with `shell: cmd` (PowerShell scripts are disabled by the execution policy):
   `echo C:\Program Files\Git\usr\bin>>"%GITHUB_PATH%"`.
2. Report commits use `git pull -q --rebase --autostash` before `git push`, because a job leaves generated files.
3. The full video never goes to a release (the home upload is about 0.2 Mbit/s, so 850 MB takes hours). The
   release has a 720p preview (CRF 30) for the owner to watch, plus the small files. **Publish video** uploads
   the local full file.
4. Upload to YouTube is chunked (8 MB) and resumable (`pipeline/publish/upload.py`). A job that times out or is
   cancelled resumes from the saved session on the next run. The access token refreshes 5 min before expiry.
   Timeout is 6 h.
5. Render retries 3 times: a VPN reconnect causes `net::ERR_NETWORK_CHANGED` in Chrome. Keep the VPN stable
   during a render (about 20 min).
6. Pixabay image URLs expire: `fetch.py` resolves them again by id through the API before downloading.
7. When the owner will shut the PC down soon, start only short jobs. **Scout assets** takes `minutes` (stop
   starting new needs after that) and `resume` (skip needs already scouted), so a long scout runs in short parts.

## Failures seen and the fix

| Symptom | Cause | Fix |
|---|---|---|
| PATH step fails with an execution-policy error | PowerShell scripts disabled | `shell: cmd` for that step |
| Checkout hangs | VPN or network dropped | restart the runner service |
| `setup-ffmpeg` "fetch failed" | node fetch through this network | curl install into `C:\ffmpeg` |
| HTTP 400 on Pixabay images | expired `/get/` URL | `fresh_url` in `fetch.py` |
| Render dies with `ERR_NETWORK_CHANGED` | VPN reconnect | 3-try loop; keep VPN stable |
| Release upload never finishes | 0.2 Mbit/s uplink | full file stays on the runner |
| Upload killed at the timeout, empty video in Studio | single-request upload | resumable upload; **Publish video** lists leftovers, **Clean up uploads** (`delete: true`) removes them |
| "cannot pull with rebase: You have unstaged changes" | generated files in the work tree | `--autostash` |
| Push of scout sheets fails with HTTP 408 | 20 MB in one push over the 0.2 Mbit/s uplink | sheets saved at JPEG quality 62, pushed in batches of 6 with retries; results kept in `C:\yt-cache\scout\<video>` and restored by the next run |
| Voice step: `TypeError: open() got an unexpected keyword argument 'metadata_errors'` | faster-whisper decodes files with PyAV, and newer PyAV dropped that argument | generate.py reads the WAV itself and passes samples to whisper; the Gemini audio was already cached, so no quota is lost |
| Plan step: `Shot s098 starts before or with s097` | two anchors got the same time where the aligner guessed unheard words | prepare_film.mjs moves the later shot 1 s on and warns; plan gates still catch a too-short shot |
| Save reports: `RPC failed; HTTP 408` | narration.mp3 pushed with the reports over the slow uplink | reports pushed first, narration in its own push with retries (a failed narration push only warns) |
| Many shots start at the same second; first sentences of a section have no real timing | whisper with the section text as `initial_prompt` skipped the opening sentences | no `initial_prompt`; unheard leading words spread by length; the log prints "heard N of M script words" per section |
| Plan step: `ENOENT ... narration.mp3` | voice skipped (timeline.json in the repo) but the narration push had failed | voice step copies the narration to `C:\yt-cache\narration\<video>.mp3`; a new step restores it; if it is in neither place, run with `regenerate_voice` |
| Render gate R5b true peak -0.8 dBTP | one-pass loudnorm overshoots the TP target after AAC | `alimiter=limit=0.79` after loudnorm in the mix |
| Render gate R5b true peak +0.6 dBTP (002 re-cut, epic songs) | a fixed -2 dB limiter is not enough for dense music after AAC | the mix measures the encoded true peak and tightens the limiter (0.71, 0.6, 0.5, 0.42) until <= -1.2 dBTP, then adds make-up gain inside the headroom so loudness stays at -14 LUFS (R5a fell to -15.5 at limiter 0.5) |
| Upload stops at 65 MB: "The write operation timed out" / "EOF occurred in violation of protocol" six times | 8 MB chunks take over 5 min at 0.2 Mbit/s and hit the socket timeout | upload.py: 2 MB chunks, halve after a failure (floor 256 KB), re-ask YouTube for the received range, up to 40 tries with backoff; timeout 600 s |
| Re-voiced video still has the old voice (001, render 35) | the repo kept the old ElevenLabs narration.mp3 and the restore step preferred it over the new Gemini audio in the runner cache | old files removed; the restore step uses the runner cache when its timeline hash matches, and fails if narration length differs from timeline.json by > 1 s |
| Render fails: 403 "this service is not available in your location" for chrome-headless-shell | checkout wipes node_modules, so Remotion downloads Chrome every run, and Google blocks Iran IPs when the VPN is off | the render step keeps a copy in C:\yt-cache\remotion-browser and restores it; turn the VPN on for the first run that fills it |
| Render gate R4 black gap at a clip start | some stock clips fade in from black | set `start` past the fade in assets.json (002: watch start 4) |
| Review sheets missing after Produce video (sheets push hung on the slow uplink) | big push of 11 JPEGs | run **Review sheets** (video, optional tag): rebuilds the sheets from `C:\yt-out\<tag>` and pushes one file per commit with retries |

## Rebuild from scratch

1. GitHub repo, Settings, Actions, Runners, New self-hosted runner (Windows x64); follow the commands, add label `Windows`.
2. Install Git for Windows, Python 3.12 (add to PATH), and a stable VPN if YouTube or Google APIs are filtered.
3. Run **Runner check**, then **Check secrets**. ffmpeg, the cache folders and Node arrive with the first **Produce video** run.
