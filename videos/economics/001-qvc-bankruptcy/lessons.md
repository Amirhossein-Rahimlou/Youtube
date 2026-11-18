# Lessons from video 001 (QVC)

First video on the channel: no published video to learn from yet (research/channel/learn.md has no lessons).
Every lesson below is now part of the system, so the next video gets it automatically.

| # | What went wrong | Where it is fixed |
|---|---|---|
| 1 | v1 looked AI-made: one template, unrelated stock, app-style cards (owner rated under 1/10) | Production system v2, docs/10, gates G1-G7 |
| 2 | Long "tick tock" under every number (owner, render 9) | One impact per number, SFX trimmed and capped, gate G6e |
| 3 | First thumbnail rejected by the owner | docs/13, Thumb engine, gate T1-T12, 3 variants, sheet ticks |
| 4 | Thumbnail arrow covered the logo wordmark; teal logo on teal | docs/13 manual ticks `no_collision`, `bg_not_brand` |
| 5 | Redesign "$14B EMPIRE" copied the #1 competitor title | gate T12 |
| 6 | Shipped at 8:12, under the 10-16 min band | plan gate G8 (warning) |
| 7 | Owner approval lived only in chat | final gate F-owner (`review/visual.json` `owner`) |
| 8 | Upload timed out after 60 min and left an empty entry in Studio | resumable upload, leftovers report in Publish video, Clean up uploads |
| 9 | Hosted-runner billing block, VPN drops, expired Pixabay URLs | self-hosted runner runbook, docs/14 |
