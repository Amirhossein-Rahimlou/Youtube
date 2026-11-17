# Review log: 001-qvc-bankruptcy

## Round 1 (render run 8): REJECTED

Gates: plan G1-G7 pass (G4d warn: voice licence), render R1-R7 pass.
Visual review of all 146 shots on the contact sheets: 8 fails, typography axis 7.

| Shot | Problem | Fix |
|---|---|---|
| s003 | portrait photo cropped full-bleed, head cut off | print style, framed on the face |
| s047 | navy Viacom logo invisible on ink | system fix: dark-side logos sit on a paper card (Logo.tsx) |
| s055 | timeline first label off-screen | system fix: short timelines stay centred, only long ones scroll (Timeline.tsx) |
| s072 | dish crop unreadable | print style |
| s096, s100 | "$-3.0B" | system fix: sign before prefix (Number.tsx) |
| s123 | value label clipped | system fix: bar length leaves room for the longest label (Bars.tsx) |
| s136 | quote speaker not named | attributed to Krystyna Taheri, QVC Group (sources.md) |

Also: s065 description corrected (archive clip shows a TV remote).
Fixes checked on local stills before the re-render.

## Round 2 (render run 9): PASSED

All 8 round-1 fails re-checked on the new sheets: fixed. Gates R1-R7 pass. Every shot pass, every axis >= 8.
Candidate goes to the owner. Upload stays blocked for monetization until the voice licence (G4d).

## Round 3 (render run 16, self-hosted Windows runner): video approved by the owner

Owner feedback on round 2: the repeated "tick" under every number was long and annoying.
System fix: number shots play one impact when the number lands; every SFX is trimmed, peak-normalised and capped (library.py); gate G6e blocks long or stacked SFX.
Gates R1-R7 pass on run 16. Owner watched the preview and approved the video (2026-11-17).
Thumbnail rejected by the owner: redesign against a written thumbnail standard before it is set.
