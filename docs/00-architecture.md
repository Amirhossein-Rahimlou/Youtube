# 00. Architecture

## Pipeline per video

| # | Stage | Who | Tool |
|---|-------|-----|------|
| 1 | Topic research: trends, news, economic data | automatic | Google Trends, YouTube search, news, FRED |
| 2 | Pick one topic from a shortlist of 5 | **human** | project chat |
| 3 | Script with sources and real numbers | automatic | AI assistant |
| 4 | Approve or edit the script | **human** | project chat / `script.md` |
| 5 | Voice-over | automatic | ElevenLabs API |
| 6 | Visuals: data charts, stock footage, captions, final render | automatic | Remotion, Pexels API |
| 7 | Review the preview; request changes or edit manually | **human** | Google Drive / CapCut |
| 8 | Publish pack: thumbnail, title, description, tags, chapters, SRT | automatic | AI assistant, image generation |
| 9 | Upload and schedule | automatic | YouTube Data API v3 |
| 10 | Weekly analytics and comment summary | automatic | YouTube Analytics API |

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
