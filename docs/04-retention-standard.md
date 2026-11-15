# 04. Retention standard (every video must pass this)

Goal: keep viewers watching. Watch time drives search and suggested traffic, and every extra minute watched is ad revenue.
Rules are compiled from current retention guides (see Sources) and turned into pipeline defaults.

## Structure (script stage)

| Rule | Target | How the pipeline applies it |
|------|--------|-----------------------------|
| Hook | Payoff or boldest claim in the first 5 seconds; first part of the title promise inside 30 seconds | Script template starts with a cold open; no greeting, no "like and subscribe" |
| Open loops | Plant a teaser in the first 2 minutes that pays off later | Script checklist: at least 2 "remember this" lines |
| Mini-payoff | One complete idea every 60 to 90 seconds | One script section per idea, 60 to 90 seconds each |
| Midpoint re-hook | Surprise or new stake at 40 to 60% of runtime | Script checklist item |
| Sentences | Under 15 words on average, active voice | Script review |
| Ending | Final payoff, then pull to the next video in the last 15 to 20 seconds | End screen hold of 18 seconds |
| Length | Over 8:00 for mid-roll ads | Voice pacing step (`--pace-only`) |

## Visuals (render stage)

| Rule | Target | Implementation |
|------|--------|----------------|
| Visual change | Every 3 to 5 seconds; never hold one frame over 5 seconds | B-roll clips rotate every 4.5 seconds inside each scene; scenes change on narration anchors |
| Real footage | Context and emotion beats use real footage | Pexels stock video per scene (`broll` queries in `scenes.json`) |
| Data | Graphics, not footage, for numbers and relationships | Chart scene types over a blurred, dimmed b-roll background |
| Motion | No static frames | Ken Burns zoom on every clip and every scene |
| On-screen text | Every major claim or number on screen, matching the voice | `stat`, `counter`, chart scenes |
| Chapters | Visible chapter title at each section start | Lower-third chapter tag, 3 seconds |
| Captions | Large, readable on mobile | Burned-in word-highlight captions, 52 px |
| End screen | Last 18 seconds reserved for end-screen elements | End card layout with empty slots |

## Audio (mix stage)

| Rule | Target | Implementation |
|------|--------|----------------|
| Voice | Clear, never masked | Narration at full level |
| Music bed | Supports energy, never distracts; about 20 dB under the voice | Royalty-free track, sidechain-ducked under the voice |
| Sound effects | Mark transitions and reveals | Soft whoosh on scene changes, tick on counters |
| Loudness | YouTube normalizes to about -14 LUFS | `loudnorm` to -14 LUFS integrated, -1 dBTP |

## After publishing

- Check Studio retention graph 1 to 2 days after publish; note the exact drop timestamps in `videos/<id>/analytics.md`.
- If mobile retention is 20% below desktop, enlarge text and simplify charts.

## Sources

- https://lenspov.com/articles/audience-retention-strategies
- https://fluxnote.io/guides/faceless-channel-retention-strategies-2026
- https://www.overseeros.com/blog/youtube-retention-architecture-2026
