# 11. Competitor benchmark: what the top business documentary channels do

Live numbers: `research/competitors/report.md` (refresh monthly with the **Research** workflow).
Snapshot 2026-11-16 (YouTube Data API, last 50 long-form uploads per channel):

| Channel | Subs | Median views | Median length | Style |
|---|---|---|---|---|
| Patrick Boyle | 1.37M | 1.33M | 32 min | presenter + charts, dry humor |
| Wendover Productions | 4.92M | 1.26M | 20 min | maps, motion graphics, stock, calm VO |
| ColdFusion | 5.26M | 949k | 19 min | cinematic b-roll, restrained text, ambient music |
| How Money Works | 1.76M | 905k | 18 min | motion graphics over conversational VO |
| Business Casual | 1.15M | 886k | 9 min | custom 2D animation, story first |
| MagnatesMedia | 1.86M | 821k | 33 min | 2.5D parallax archive photos, movie-trailer sound, dark music |
| Economics Explained | 2.89M | 564k | 17 min | stock + charts, presenter |
| Modern MBA | 848k | 451k | 37 min | slide-style animation, analytical VO |
| Logically Answered | 930k | 215k | 16 min | stock + archive, research-led |
| Wall Street Millennial | 372k | 120k | 16 min | filings, charts, screen captures |

Outliers (views >= 2.5x the channel median) are almost all company or tycoon stories:
"How Dollar Shave Club Lost Everything" (7x), "Why Crumbl Cookies Can't Survive" (5x),
"Rockefeller: The World's First Billionaire" (9.5x). 40% of outlier titles start with Why/How,
median 7 words, almost none are questions.

## Editing techniques that repeat across the leaders

Collected from editing breakdowns of MagnatesMedia, FiNaius, Johnny Harris / Vox and retention-editing
guides (sources below). Our pipeline implements each one:

| Technique | Who | Our implementation |
|---|---|---|
| Real archive photos made to move (2.5D parallax, push-ins, prints on a desk) | MagnatesMedia, FiNaius, ColdFusion | `photo` shot: full-bleed push to a focus point, or print-with-tape over its own blurred copy |
| Newspaper clippings with highlighter on the key words | Johnny Harris, Vox | `headline` shot + `Marker` |
| Documents typed out, stamped | MagnatesMedia, Wall Street Millennial | `docket` shot |
| Animated maps that fly to the place | Wendover, Johnny Harris | `map` shot (US Albers, state focus, pins) |
| Charts drawn on, camera follows the line | How Money Works, Patrick Boyle | `line`, `bars` shots |
| Kinetic typography for the key line | Business Casual, Vox | `kinetic` shot |
| Film grain + vignette over mixed sources | FiNaius, ColdFusion | global texture layer |
| Visual change every 2-5 s; bursts of fast cuts every 2-3 min | all | gates G1 |
| Whoosh on motion, impact on reveals, foley (paper, coins, typing) | MagnatesMedia, FiNaius | automatic SFX map |
| Dark/tense music that changes per chapter; silence before reveals | MagnatesMedia, ColdFusion | music cues + drops |
| Chapter title cards | Wendover, MagnatesMedia | `chapter` shot |
| Hook = outcome first, no logo intro | all outliers | script standard + G1d/G1e |
| No burned-in captions | all long-form leaders | captions as SRT only |

## Measured editing metrics

`research.py` tries to measure cuts per minute, shot length and loudness of outlier videos with
yt-dlp. YouTube blocks downloads from GitHub runners (2026-11-16), so these columns stay empty for
now; the targets in docs/10 come from the published breakdowns and retention guides below.
To measure locally: `MEASURE_EDITING=1 python3 pipeline/research/research.py competitors` on a home
connection.

## Sources

- https://outlierkit.com/resources/faceless-business-documentary-channels/
- https://theworldandaro.blogspot.com/2026/01/how-did-magnatesmedia-finaius-create.html
- https://air.io/en/youtube-hacks/advanced-retention-editing-cutting-patterns-that-keep-viewers-past-minute-8
- https://blog.autonolab.com/blog/2025-07-23-editing-as-the-final-rewrite-pace-contrast-and-sonic-architecture/
- https://www.premiumbeat.com/blog/replicating-vox-motion-graphic/
- https://medium.com/@LMK_writing/how-johnny-harris-mastered-visual-storytelling-on-youtube-343ddf9160ec
