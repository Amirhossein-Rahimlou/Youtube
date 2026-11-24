# Thumbnail gate (docs/13): 003-costco-13-billion

Title: How Costco Makes Money (It's Not the Groceries)
Picked: card-not-food

## card-not-food: FAIL

| | Check | Value | Target | |
|---|---|---|---|---|
| T1 | Size and format | 1280x720, 1114 KB | 1280x720 PNG under 2 MB | pass |
| T2 | Overlay text is short | 3 words: $13B FROM THIS | 1-4 words | pass |
| T3 | Text adds to the title instead of repeating it | shared: none | <= 1 shared word | pass |
| T4 | Every number is in the sources | unsourced: none | 0 unsourced numbers | pass |
| T5 | Readable on a phone | smallest line 86 px | >= 110 px at 1280 wide | FAIL |
| T6 | One focal subject (two for versus) | 1 subject(s), layout hero | hero: 1, versus: 2 | pass |
| T7 | Bottom-right corner is free for the duration badge | 0.00% edge pixels | <= 0.2% edge pixels in x > 1050, y > 590 | pass |
| T8 | Strong light/dark contrast (grayscale test) | RMS contrast 0.28 | >= 0.18 | pass |
| T9 | Saturated, not grey | colourfulness 68 | >= 40 (Hasler-Suesstrunk) | pass |
| T10 | Stands out from YouTube's red/white/black interface | 12% of pixels | <= 35% | pass |
| T12 | Differs from the top competitor videos | checked against 10 titles | <= 1 shared word (topic words excluded) with each top-10 title | pass |
| T11 | House style (palette and layout from the Thumb component) | bg teal, layout hero | bg in ['navy', 'orange', 'purple', 'teal'] | pass |

## hot-dog: FAIL

| | Check | Value | Target | |
|---|---|---|---|---|
| T1 | Size and format | 1280x720, 1163 KB | 1280x720 PNG under 2 MB | pass |
| T2 | Overlay text is short | 3 words: $1.50 SINCE 1985 | 1-4 words | pass |
| T3 | Text adds to the title instead of repeating it | shared: none | <= 1 shared word | pass |
| T4 | Every number is in the sources | unsourced: none | 0 unsourced numbers | pass |
| T5 | Readable on a phone | smallest line 77 px | >= 110 px at 1280 wide | FAIL |
| T6 | One focal subject (two for versus) | 1 subject(s), layout hero | hero: 1, versus: 2 | pass |
| T7 | Bottom-right corner is free for the duration badge | 0.00% edge pixels | <= 0.2% edge pixels in x > 1050, y > 590 | pass |
| T8 | Strong light/dark contrast (grayscale test) | RMS contrast 0.32 | >= 0.18 | pass |
| T9 | Saturated, not grey | colourfulness 50 | >= 40 (Hasler-Suesstrunk) | pass |
| T10 | Stands out from YouTube's red/white/black interface | 16% of pixels | <= 35% | pass |
| T12 | Differs from the top competitor videos | checked against 10 titles | <= 1 shared word (topic words excluded) with each top-10 title | pass |
| T11 | House style (palette and layout from the Thumb component) | bg purple, layout hero | bg in ['navy', 'orange', 'purple', 'teal'] | pass |

## half-profit: FAIL

| | Check | Value | Target | |
|---|---|---|---|---|
| T1 | Size and format | 1280x720, 1041 KB | 1280x720 PNG under 2 MB | pass |
| T2 | Overlay text is short | 3 words: HALF THE PROFIT | 1-4 words | pass |
| T3 | Text adds to the title instead of repeating it | shared: none | <= 1 shared word | pass |
| T4 | Every number is in the sources | unsourced: none | 0 unsourced numbers | pass |
| T5 | Readable on a phone | smallest line 77 px | >= 110 px at 1280 wide | FAIL |
| T6 | One focal subject (two for versus) | 1 subject(s), layout hero | hero: 1, versus: 2 | pass |
| T7 | Bottom-right corner is free for the duration badge | 0.00% edge pixels | <= 0.2% edge pixels in x > 1050, y > 590 | pass |
| T8 | Strong light/dark contrast (grayscale test) | RMS contrast 0.21 | >= 0.18 | pass |
| T9 | Saturated, not grey | colourfulness 82 | >= 40 (Hasler-Suesstrunk) | pass |
| T10 | Stands out from YouTube's red/white/black interface | 15% of pixels | <= 35% | pass |
| T12 | Differs from the top competitor videos | checked against 10 titles | <= 1 shared word (topic words excluded) with each top-10 title | pass |
| T11 | House style (palette and layout from the Thumb component) | bg navy, layout hero | bg in ['navy', 'orange', 'purple', 'teal'] | pass |

Variants passing: 0 (need >= 3 for Test & Compare). Picked variant passes: False.
**FAIL**
