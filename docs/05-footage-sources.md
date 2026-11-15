# 05. Footage sources

Every source the b-roll fetcher (`pipeline/footage/fetch.py`) uses. Keep this list current when a source is added, removed or changes its terms.
Only sources with free commercial use are allowed, because the channel is monetized.

| # | Source | Media | Key (GitHub secret) | License for us | Attribution | Status |
|---|--------|-------|---------------------|----------------|-------------|--------|
| 1 | Pixabay | video + photo | `PIXABAY_API_KEY` (free, https://pixabay.com/api/docs/ after login) | Pixabay Content License, commercial use OK | Not required; we credit anyway | Waiting for key |
| 2 | Pexels | video + photo | `PEXELS_API_KEY` (free) | Pexels License, commercial use OK | Not required; we credit anyway | New keys paused (2026-11-15); auto-used if a key appears |
| 3 | Wikimedia Commons | photo + video | none | CC0, CC BY, CC BY-SA, public domain (varies per file) | Required: author + license, written to `build/credits.md` | Active |
| 4 | Openverse (WordPress) | photo | none | CC filtered to `commercial,modification` | Required, written to credits | Active |
| 5 | Internet Archive | historical video | none | Public domain only (`licenseurl:*publicdomain*`) | Credited | Active (`archive` queries) |
| 6 | Unsplash | photo | `UNSPLASH_ACCESS_KEY` (free, https://unsplash.com/developers) | Unsplash License, commercial use OK | Credited; download ping sent as required | Optional, add key to enable |
| 7 | NASA Image Library | photo | none | Public domain (NASA media guidelines; no endorsement implied) | Credited | Active (`nasa` queries) |

## How a scene picks clips

`scenes.json` fields per scene: `broll` (generic stock), `wiki` (real people, companies, places), `archive` (historical footage), `nasa` (space and Earth).
The fetcher takes one clip from each source in turn (archive, real photos, stock video, then stock photos) until the scene has 4 clips. The same file is never used twice in a video.

## Rules

- Never use a real logo or a real person's photo in a way that suggests endorsement.
- Wikimedia/Openverse BY-SA files: keep the credit line in the description.
- Do not add sources that forbid automated download or commercial use (for example Getty, Shutterstock previews, YouTube rips).

## Candidates to add later

| Source | Why | Blocker |
|--------|-----|---------|
| Coverr | Free stock video API | Needs API key |
| Library of Congress | Historical US photos, many free to use | Rights vary per item; needs a rights filter |
| Europeana | European archives, CC filters | Needs API key |
| Flickr Commons | Historical photos, no known copyright | Needs API key |
| Smithsonian Open Access | CC0 museum images | Needs api.data.gov key |
