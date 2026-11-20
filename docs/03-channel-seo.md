# 03. Channel setup and SEO

Channel settings live in `channels/<channel>/seo.yaml`. Brand images live in
`channels/<channel>/brand/` (HTML sources in `src/`, rendered PNGs next to them).

## Automatic part (GitHub Actions)

Run **Actions > Channel setup > Run workflow**. It sets:

- Channel description (keywords in the first 150 characters, shown in search).
- Channel keywords (limit 500 characters).
- Country `US` (highest ad rates) and default language `en`.
- Banner image (`brand/banner.png`, 2560x1440, text inside the 1546x423 safe area).
- Five public playlists with keyword titles and descriptions. Playlists rank in
  search and raise session time.

Tick **dry_run** to validate the config only. The refresh token needs the
`youtube.force-ssl` scope (guide 02, step 8).

## Manual part (YouTube Studio, no API exists)

1. **Customization > Branding > Picture**: upload `brand/logo.png`.
2. Watermark and "not made for kids" are set by the workflow (`watermark`, `made_for_kids` in seo.yaml).
3. **Customization > Basic info > Links**: add a link titled "Sources and data" to the channel home page. Add a contact email for business inquiries.
4. **Settings > Upload defaults > Basic info**:
   - Description: paste `channels/economics/upload-description.md`.
   - Visibility: Private (the pipeline publishes after review).
5. **Settings > Upload defaults > Advanced settings**:
   - License: Standard YouTube License. Category: Education.
   - Language and caption language: English.
   - Comments: On, hold potentially inappropriate comments for review.
7. **Settings > Channel > Feature eligibility**: verify the phone number. It unlocks custom thumbnails and videos longer than 15 minutes.
8. **Customization > Layout**: after 3 videos exist, add sections "Popular videos" and each playlist.

## Video-level SEO rules (applied by the upload stage)

The full standard, with gates U1-U22 and the release routine, is docs/21. Summary:

- Title: main keyword first, 50 to 60 characters, no clickbait.
- Description: first 2 lines repeat the title keyword; chapters; sources; disclaimer.
- Tags: 5 to 10, exact search phrases. Tags matter little; title and description matter most.
- Captions: upload the script as an English caption file. YouTube indexes it.
- Thumbnail: 1280x720, 3 words max, one chart or object, high contrast.
- Every video goes in at least one playlist and has an end screen to the next video.
