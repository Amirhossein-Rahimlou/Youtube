# Thumbnail gate (docs/13): 002-nvidia-without-jensen

Title: Nvidia Lost Jensen Huang. Then It Made $65 Billion.
Picked: after-jobs

## one-man: PASS

| | Check | Value | Target | |
|---|---|---|---|---|
| T1 | Size and format | 1280x720, 1197 KB | 1280x720 PNG under 2 MB | pass |
| T2 | Overlay text is short | 3 words: $1.8T ONE MAN | 1-4 words | pass |
| T3 | Text adds to the title instead of repeating it | shared: none | <= 1 shared word | pass |
| T4 | Every number is in the sources | unsourced: none | 0 unsourced numbers | pass |
| T5 | Readable on a phone | smallest line 111 px | >= 110 px at 1280 wide | pass |
| T6 | One focal subject (two for versus) | 1 subject(s), layout hero | hero: 1, versus: 2 | pass |
| T7 | Bottom-right corner is free for the duration badge | 0.00% edge pixels | <= 0.2% edge pixels in x > 1050, y > 590 | pass |
| T8 | Strong light/dark contrast (grayscale test) | RMS contrast 0.29 | >= 0.18 | pass |
| T9 | Saturated, not grey | colourfulness 60 | >= 40 (Hasler-Suesstrunk) | pass |
| T10 | Stands out from YouTube's red/white/black interface | 16% of pixels | <= 35% | pass |
| T12 | Differs from the top competitor videos | checked against 10 titles | <= 1 shared word (topic words excluded) with each top-10 title | pass |
| T11 | House style (palette and layout from the Thumb component) | bg navy, layout hero | bg in ['navy', 'orange', 'purple', 'teal'] | pass |

## without-him: PASS

| | Check | Value | Target | |
|---|---|---|---|---|
| T1 | Size and format | 1280x720, 1099 KB | 1280x720 PNG under 2 MB | pass |
| T2 | Overlay text is short | 3 words: $65B WITHOUT HIM | 1-4 words | pass |
| T3 | Text adds to the title instead of repeating it | shared: none | <= 1 shared word | pass |
| T4 | Every number is in the sources | unsourced: none | 0 unsourced numbers | pass |
| T5 | Readable on a phone | smallest line 111 px | >= 110 px at 1280 wide | pass |
| T6 | One focal subject (two for versus) | 1 subject(s), layout hero | hero: 1, versus: 2 | pass |
| T7 | Bottom-right corner is free for the duration badge | 0.00% edge pixels | <= 0.2% edge pixels in x > 1050, y > 590 | pass |
| T8 | Strong light/dark contrast (grayscale test) | RMS contrast 0.31 | >= 0.18 | pass |
| T9 | Saturated, not grey | colourfulness 61 | >= 40 (Hasler-Suesstrunk) | pass |
| T10 | Stands out from YouTube's red/white/black interface | 22% of pixels | <= 35% | pass |
| T12 | Differs from the top competitor videos | checked against 10 titles | <= 1 shared word (topic words excluded) with each top-10 title | pass |
| T11 | House style (palette and layout from the Thumb component) | bg purple, layout hero | bg in ['navy', 'orange', 'purple', 'teal'] | pass |

## after-jobs: PASS

| | Check | Value | Target | |
|---|---|---|---|---|
| T1 | Size and format | 1280x720, 1225 KB | 1280x720 PNG under 2 MB | pass |
| T2 | Overlay text is short | 2 words: SAME STORY? | 1-4 words | pass |
| T3 | Text adds to the title instead of repeating it | shared: none | <= 1 shared word | pass |
| T4 | Every number is in the sources | unsourced: none | 0 unsourced numbers | pass |
| T5 | Readable on a phone | smallest line 148 px | >= 110 px at 1280 wide | pass |
| T6 | One focal subject (two for versus) | 2 subject(s), layout versus | hero: 1, versus: 2 | pass |
| T7 | Bottom-right corner is free for the duration badge | 0.00% edge pixels | <= 0.2% edge pixels in x > 1050, y > 590 | pass |
| T8 | Strong light/dark contrast (grayscale test) | RMS contrast 0.30 | >= 0.18 | pass |
| T9 | Saturated, not grey | colourfulness 61 | >= 40 (Hasler-Suesstrunk) | pass |
| T10 | Stands out from YouTube's red/white/black interface | 19% of pixels | <= 35% | pass |
| T12 | Differs from the top competitor videos | checked against 10 titles | <= 1 shared word (topic words excluded) with each top-10 title | pass |
| T11 | House style (palette and layout from the Thumb component) | bg orange, layout versus | bg in ['navy', 'orange', 'purple', 'teal'] | pass |

Variants passing: 3 (need >= 3 for Test & Compare). Picked variant passes: True.
**PASS**
