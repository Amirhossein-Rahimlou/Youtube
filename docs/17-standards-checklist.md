# 17. Standards checklist (read at the start of every task, every channel)

Owner rule (2026-11-20): every request, whatever it is about, re-applies **all** standards set so far. A new channel
starts at the bar of the best channel, never lower. Nothing may feel repeated from one video to the next. If a rule
is missing, add it here and to the gates; never skip one. When delivering, say which of these ran.

## A. Before work starts

- [ ] Read docs/10 (production system), docs/13 (thumbnails), docs/15 (portfolio), the channel doc (docs/16 for
      Minute Zero) and this file. Pull main: other threads change shared code daily.
- [ ] Channel files exist: `channels/<ch>/` channel.yaml (theme, voice, rpm_points), seo.yaml, competitors.yaml,
      manual-checks.yaml, upload-description.md, brand/.
- [ ] New channel: name and handle pass gate N4 (docs/20, `pipeline/channel/name_check.py` + judged scores).
- [ ] Niche gate N1-N3 passed (`research/niches/<name>/report.md`).

## B. Topic and script

- [ ] Topic research: score >= 75 and high potential (median top-10 >= 300k, >= 3 small-channel wins). G9 blocks otherwise.
- [ ] Angle: the question the top videos leave open; title and thumbnail differ from the top 10 (T12).
- [ ] Script: 10-16 min (G8), six beats, result in the first 5 s, >= 2 open loops paid off, re-hook every 2-3 min,
      sentences < 15 words, every line can be shown, every fact in sources.md.
- [ ] Owner gates: topic + script approval, then the video, then the thumbnail (F-owner). "Good" on one part is not
      approval of the whole.

## C. Visuals

- [ ] Find before generate (docs/10 section 4). Every pick chosen on a scout sheet. No AI images of real people or events.
- [ ] Plan gates G1-G7: shot length, >= 9 shot types, no type 3x in a row, <= 35% per type, 50-88% hard cuts,
      footage matches the words, <= 15% generic, licenses and credits, every fact shot has `src`, design lint.
- [ ] Channel theme (docs/15 section 3) plus a per-video `look` that changes >= 50% of slots from the previous video (G12).
- [ ] Minute Zero: story clock (G10) and 3D reconstructions (docs/18, G13a-c): >= 8 scene3d shots and >= 15% of
      runtime, each set traced from named real plans and sources, no set or camera move reused whole, `--still`
      look check before every full render.
- [ ] Craft and retention (docs/23, from each channel's `edit.craft_from`): script markers for stakes, open loops and
      re-hooks (G17a-e), a visual reset every 40 s (G17f), moving cameras, varied shot scale and lenses, screen
      direction, people in shot, motivated light and haze (G16a-f), animated people that route around furniture at
      human speed (G13d-f).
- [ ] Render gates R1-R7 (format, >= 8:00, no freezes, no black, -14 LUFS, true peak <= -1 dBTP, no dead air, >= 12 changes/min).
- [ ] Visual review loop: every shot pass, every axis >= 8 against the benchmark channels; log each round.

## D. Sound

- [ ] Voice: the channel's own Gemini voice (docs/15 2a); never two voices in one video; commercial license (G4d).
- [ ] Music via `pipeline/audio/music.py pick` (G11a-f): serious songs only, an opening song no video has opened
- [ ] Score follows the story (docs/10 5d): roles hook/bed/build/peak/outro, energy fits role, never energy 5 (G14a-d); measured mix: music >= 18 LU under the voice, peak/hook lift over bed (R8a-d); Gemini listening review >= 8 on every axis (R9)
      with (all channels), <= 50% shared with the channel's previous video, cues <= 150 s, no repeat back to back.
- [ ] SFX: 8-32 per minute, each <= 1.5 s, one hit per number, no ticking under numbers (G6).
- [ ] SFX never repeated (5 takes per id, same take not within 20 s, G6f) and under the voice but audible (R10a/b).

## E. Thumbnail and publish

- [ ] 3 variants, thumbnail gate T1-T12, sheet ticks, owner pick.
- [ ] Upload private first from the channel's own account (`YOUTUBE_*_<CHANNEL>` secrets; upload.py checks the
      account), captions SRT, credits and sources in the description, altered-content disclosure when 3D could look real.
- [ ] Upload standard docs/21: publish.json has keyword, hashtags, playlist, next_video, altered_content,
      pinned_question; upload gates U1-U22 pass (title, description, chapters, tags, settings, files).
- [ ] Release through **Go live** only: Studio checklist ticked (checks clear, end screen, cards, Test & Compare),
      scheduled at the channel slot, pinned comment posted and pinned, 48 h / 7 d packaging checks (docs/21 section 7).

## F. No repetition across videos (all channels)

- [ ] Music: G11b-d. Look: G12. 3D: no set, building or vehicle model reused whole between videos (G13c); shared
      parts (props, materials, human figures, camera rigs) are fine.
- [ ] Thumbnails: layout + background colour not the same pair as the channel's previous video.
- [ ] Shot order: the cold open does not reuse the previous video's shot-type sequence.

## H. Shorts (docs/22, every channel)

- [ ] Channel has `channels/<ch>/shorts.yaml`; the Shorts benchmark (`research/shorts/<ch>/report.md`) is under 35 days old.
- [ ] Idea proven: cut from a long video that passed G9, or a standalone idea with shortstopic >= 70 (S0).
- [ ] Made with `shorts.py new` (least recently used format and hook, fresh look); format, hook, look, songs and the
      opening shot sequence differ from the previous Short (S8).
- [ ] Plan gates S0-S10 plus every long-form gate that applies (licences, sources, sound, music, look, design lint);
      render gates SR1-SR7, R8, R10; upload gates SU1-SU12; visual review and owner approval (final).
- [ ] Real pictures carry the Short (S5); no AI images of real people or events; captions show numbers as figures.
- [ ] Released after its long video is public, at a Shorts slot, inside the monthly cap and share; Related video set.

## G. Process

- [ ] Git per amir-git-rules: main only, author and committer Amir, no AI trace, check before push.
- [ ] Every system change documented (docs/, setup-log) and pushed; runner jobs short when the PC may shut down
      (docs/14); Gemini quota coordinated between threads.
