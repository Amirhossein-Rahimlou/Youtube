# YouTube automation

Production pipeline for faceless, English-language explainer channels.
The first channel is **economics and business explained with real data**.

Everything is automated except three human checkpoints:

1. Pick the topic from a shortlist.
2. Approve or edit the script.
3. Review or edit the rendered video.

## Where things live

| What | Where |
|------|-------|
| Code, configs, scripts, metadata, docs | This repository |
| Audio, video renders, thumbnails, raw footage | Google Drive, folder `YouTube Automation` |
| API keys and tokens | GitHub repository secrets (never committed) |

## Repository layout

```
channels/<channel>/channel.yaml   channel identity, voice, style, schedule
videos/<channel>/<id>/            one folder per video: brief, script, metadata
pipeline/                         code for each pipeline stage
studio/                           controller, local-AI gateway, task queue, workers, scheduler, dashboard
.github/workflows/                automation (render, upload, reports)
docs/                             step-by-step rebuild guide and setup log
```

## Studio controller (local AI, workers, many channels)

`studio/` runs the whole line from one PC with local models (Ollama), extra worker PCs and a dashboard,
on top of the same `pipeline/` scripts and gates. Start with [docs/24-studio.md](docs/24-studio.md):
`pip install -r studio/requirements.txt`, then `python -m studio serve`.

## Rebuild from scratch

Follow `docs/` in numeric order. Every manual step taken during setup is
recorded in `docs/setup-log.md`.
