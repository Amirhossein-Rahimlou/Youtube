# 00. Architecture

The production system (stages, standards, gates, review loop) is specified in
[10-production-system.md](10-production-system.md). Benchmark of the top channels: [11](11-competitor-benchmark.md).

Since 2026-12-05 the stages can also be run by the studio controller (local models, worker PCs, scheduler,
dashboard): [24-studio.md](24-studio.md). The GitHub workflows below still work unchanged.

## Pipeline per video (summary)

| # | Stage | Who | Tool |
|---|-------|-----|------|
| 1 | Competitor benchmark + topic validation | automatic | Actions **Research** (YouTube Data API) |
| 2 | Pick the topic | **human** | project chat |
| 3 | Script with sources | writer session | `script.md`, `sources.md` |
| 4 | Approve the script | **human** | project chat |
| 5 | Voice-over | automatic | ElevenLabs |
| 6 | Find assets first (scout, license filter, review sheets) | automatic + writer | Actions **Scout assets**, **Sound library** |
| 7 | Edit decision list | writer session | `shots.json` |
| 8 | Render + gates + review sheets | automatic | Actions **Produce video** (Remotion Film engine) |
| 9 | Visual review, forced revisions until pass | reviewer session | `review/visual.json` |
| 10 | Watch the candidate | **human** | GitHub release |
| 11 | Upload and schedule | automatic | YouTube Data API v3 |
| 12 | Weekly analytics | automatic | YouTube Analytics API |

## Where each stage runs

- Research and script writing: scheduled AI assistant sessions.
- Render, upload, reports: GitHub Actions (2,000 free minutes per month on private repos).
- Approvals: the project chat.

## Known constraint: unverified API uploads are private

YouTube locks videos uploaded through an unaudited API project to private.
Until the Google audit passes, the pipeline uploads as private and the owner
clicks Publish (or schedules) in YouTube Studio. Apply for the audit once the
channel has a few videos.

## Content policy guard rails

YouTube demonetizes templated, repetitive, or shock content, and AI personas
that pose as experts on finance, health, or law. Every video must have an
original angle, real sources, and no investment advice.
