# 05. Footage sources

Every source the asset scout (`pipeline/assets/sources.py`, `scout.py`) searches. Picks are pinned in each video's `assets.json` after review on the scout sheets (docs/10 section 4); `pipeline/assets/fetch.py` downloads them and re-checks the license. Keep this list current when a source is added, removed or changes its terms.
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

## How a shot gets its asset

1. The writer lists needs in `scout.json` (real subjects first: people, companies, places, logos).
2. **Scout assets** searches the sources in "real subject first" order and drops blocked licenses.
3. The reviewer opens the numbered sheet and pins the candidate that shows exactly what the line says.
4. Stock video (Pixabay, Pexels) is searched only for context needs; Internet Archive only when a need asks for it.

Sound sources (SFX, music) are listed in `pipeline/audio/library.py` and pinned in `pipeline/audio/library.lock.json`.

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
