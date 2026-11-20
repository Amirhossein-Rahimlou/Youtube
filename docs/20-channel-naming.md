# 20. Channel naming standard (gate N4)

Set 2026-11-20 by the owner. Every new channel name and handle passes this standard before the owner creates the
channel. Names are chosen when the channel is about to be created, not earlier.

## Hard rules (checked by `python pipeline/channel/name_check.py "<Name>" "<handle>"`)

| Rule | Why |
|---|---|
| N4a: 1-3 words, at most 20 characters | short names are remembered and fit a thumbnail, logo and the mobile header |
| N4b: handle = the name without spaces (a suffix like `TV`, `HQ`, `Show` only when the plain one is taken), 3-30 characters, letters/digits/`.`/`_`/`-` only | viewers type and say the handle; YouTube handle limits |
| N4c: no digits, no year, no hyphen or underscore in the name | digits and symbols break "say it once, find it" and date the channel |
| N4d: no trend words (`AI`, `GPT`, `crypto`, `2026`, `viral`, `shorts`) | the channel must outlive the trend |
| N4e: no words that YouTube or advertisers read as clickbait or unsafe (`shocking`, `exposed`, `insane`, `secret`) | brand safety and RPM |

## Judged rules (Claude scores each 1-5, every one must be 4 or more)

1. Radio test: a listener can spell it after hearing it once. No double letters at word joins, no odd spelling.
2. Niche signal: a new viewer guesses the topic from the name, without a narrow keyword that locks the channel into one sub-topic.
3. Memorable: one image or idea (a place, an object, a phrase), not two generic words glued together.
4. Unique: no YouTube channel over 10k subscribers with the same or a near name, no registered trademark in the niche
   (USPTO / EUIPO search), not a real person or organisation (impersonation policy).
5. Dub-safe: easy to say in English, German and Spanish (planned dub tracks).
6. Visual: works as a 1-2 letter mark for the logo and watermark.
7. Searchable: a search for the exact name shows nothing else above it (owner checks on YouTube and Google).

## Owner checks (Claude cannot reach YouTube)

- The handle is free (YouTube Studio shows it when creating the channel). If taken, use the next candidate, never a
  random suffix.
- YouTube allows about two name changes in 14 days, so the final name is set once, after this check.

## Output

Give the owner three candidates per channel, ranked, each with the hard-rule result and the seven scores.
Record the chosen name in the channel's doc and `channel.yaml`.
