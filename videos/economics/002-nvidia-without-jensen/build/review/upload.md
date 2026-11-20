# Review gates: upload - PASS

| Gate | Check | Value | Target | Result |
|---|---|---|---|---|
| U1 | Title length | 51 chars | 30-70 (best 45-60: not cut on mobile or in search) | pass |
| U1b | Title words | 9 words | <= 10 (V2) | pass |
| U2 | Main keyword set | Jensen Huang resigns | publish.json keyword: the exact phrase people search | pass |
| U2b | Keyword's main word early in the title | 'jensen' in the first 45 chars | the topic word (company, person, event) leads the title | pass |
| U3 | Title is clean | clean | no < > # |, emoji, '!', clickbait phrases or shouting words (acronyms <= 5 letters are fine) | pass |
| U4 | Title is our own (not a top-10 copy) | 29% shared with 'Nvidia CEO Jensen Huang Resigned | Dharmendra Sir' | <= 60% of title words shared with any top-10 title | pass |
| U5 | Two alternative titles for Test & Compare | 2 alternatives | 2 distinct, 30-70 chars | pass |
| U6 | Description size | 4291 bytes | 1-5000 bytes, no < > | pass |
| U7 | Keyword in the first 150 characters | on november 12, 2026, jensen huang resigned as nvidia's ceo, effective immediate... | every word of 'Jensen Huang resigns' (word stems) | pass |
| U7b | Opening is a hook, not filler or a link | ok | no 'in this video', greetings or links in the first 150 chars | pass |
| U8 | Chapters valid | 9 chapters, first 0 s | >= 3, first 0:00, ascending, each >= 10 s, labels <= 50 chars | pass |
| U9 | Sources linked in the description | 17 links after 'Sources' | >= 3 (rest in the pinned comment) | pass |
| U10 | Every licensed asset credited in the description | 33/33 authors | all (CC BY needs attribution) | pass |
| U10b | Music credited | ok | music licence line in the description | pass |
| U11 | Subscribe link | present | seo.yaml upload.subscribe in the description | pass |
| U11b | Watch-next link | missing | publish.json next_video or playlist_url (session time) | warn |
| U12 | Hashtags | 3: #nvidia #economics #business | 2-3, relevant, none in the title (more than 3 dilutes; > 60 voids all) | pass |
| U13 | Disclaimer | present | contains 'not financial advice' | pass |
| U14 | Tags | 12 tags, 176/500 | 8-15, unique, <= 450 of 500 (YouTube counts quotes and commas) | pass |
| U14b | First tag is the main keyword | jensen huang resigns | Jensen Huang resigns | pass |
| U14c | No other channel's name as a tag | none | misleading metadata breaks the spam policy | pass |
| U15 | Category set for the channel | 27 | seo.yaml upload.category_id | pass |
| U16 | Altered or synthetic content decided | {"value": false, "reason": "Real licensed photos, charts, maps and kinetic text; no realistic AI or 3D scene of a real person or event."} | publish.json altered_content {value, reason}: true when a realistic scene could be taken for real footage | pass |
| U17 | Playlist chosen | Business Breakdowns: Why Companies Rise and Fall | a playlist title from seo.yaml | pass |
| U18 | Pinned-comment question | Is a company worth more with its founder, or was Jensen Huan | publish.json pinned_question: one open question that viewers can answer (starts the comments) | pass |
| U19 | Publish slots set | Tue 18:00, Fri 18:00 | seo.yaml upload.slots_utc | pass |

## Forced revisions (all must be fixed, then re-run)

- [U11b] Set publish.json next_video to the channel's best related video (or playlist_url for the first videos)
