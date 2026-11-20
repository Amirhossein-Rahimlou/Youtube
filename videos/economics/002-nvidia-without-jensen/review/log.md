# Visual review log: 002-nvidia-without-jensen

## Round 1 - render 25 (run 44571469451)
Render gates pass. Fails: s020 (jensen-old print, face cropped), s126 (Kress print, lower face only),
s139/s140 (Cook, Jobs heads cut), s169 (label "1993 - 2026" under a close-up reads like an obituary).
Thumbnails: black Nvidia/Apple wordmarks on dark backgrounds, low contrast, no face.
Changes: print `pos` "50% 15%" on s020/s126/s139, `focus` [0.5, 0.2] on s140, s169 label "CEO 1993-2026 / 33 years in charge";
all three thumbnails use the Jensen Huang photo (after-jobs: Jensen vs Jobs).

## Round 2 - render 28 (run 44600165390)
All render gates pass. Every fixed shot checked on the new sheets; all 177 shots pass, all axes >= 8.
The 720p preview release upload failed (home uplink); the owner watches the full file on the runner PC
(C:\yt-out\render-002-nvidia-without-jensen-28). Owner approval of video and thumbnail still pending.

## Owner review - render 28 (2026-11-20): not approved
Opening song playful and identical to 001 (song, length, feel); the whole look a copy of 001. System changes:
music pools + music.py + G11, look slots + G12. 002 re-cut with a new soundtrack (music.json) and look
(cyan, slate chapters, tally ledgers, split numbers, plate photos, cool grade). Thumbnail pick: after-jobs.

## Round 3 - render 31 (run 44682191488)
All plan and render gates pass (G11 music, G12 look 6/8, R5a -14.1 LUFS, R5b -1.6 dBTP after the new limiter loop).
Sheets checked: slate chapters, tally ledgers, split numbers, plate photos and the cool grade all render cleanly.
Owner approved render 31 and the after-jobs thumbnail on 2026-11-20.
