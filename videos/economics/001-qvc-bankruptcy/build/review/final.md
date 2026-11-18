# Review gates: final - REJECTED

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| F-plan | plan gates passed | pass | pass | pass |
| F-render | render gates passed | pass | pass | pass |
| F-shots | Every shot passes visual review | 0 failed | 0 | pass |
| F-scores | Craft scores | {"relevance": 8, "variety": 9, "typography": 9, "motion": 8, "sound": 8, "brand": 9, "legal": 9, "hook": 8} | every axis >= 8/10 | pass |
| F-thumbs | Thumbnail gate passed | pass | build/review/thumbs.json pass | pass |
| F-thumb-review | Thumbnail sheet reviewed | 0/5 ticked | all ticked | FAIL |
| F-owner | Owner approved video and thumbnail | {"video": "approved 2026-11-17 (watched the run 16 preview)", "thumbnail": "pending (first design rejected 2026-11-17)"} | owner.video and owner.thumbnail 'approved <date>' | FAIL |

## Forced revisions (all must be fixed, then re-run)

- [F-thumb-review] review/visual.json thumbs.checks.readable_168: tick after checking thumbs-sheet.jpg
- [F-thumb-review] review/visual.json thumbs.checks.no_collision: tick after checking thumbs-sheet.jpg
- [F-thumb-review] review/visual.json thumbs.checks.bg_not_brand: tick after checking thumbs-sheet.jpg
- [F-thumb-review] review/visual.json thumbs.checks.one_idea_each: tick after checking thumbs-sheet.jpg
- [F-thumb-review] review/visual.json thumbs.checks.paid_off_60s: tick after checking thumbs-sheet.jpg
- [F-owner] review/visual.json owner.thumbnail: show the owner and record 'approved <date>' only after he says so
