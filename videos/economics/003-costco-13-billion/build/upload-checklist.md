# Studio steps for How Costco Makes Money (It's Not the Groceries)

YouTube has no API for these. Do them in YouTube Studio > Content > the video, in this order. Tick them in
published.json `manual` (golive.py refuses to publish until the ones marked * are ticked).

1. * checks_clear: Details > Checks: copyright and ad suitability both say "No issues found". Wait for the
   check to finish (up to 30 min after HD processing). A claim = do not publish; tell the producer.
2. * end_screen: Editor > End screen: "Best for viewer" video element + Subscribe element, over the last 15-20 s
   (the end card in our render leaves that space free). Use the template "Ours" after the first time.
3. * cards: Editor > Cards: 1-2 cards at the re-hook moments (1:33, 3:01) to the best related video. Never in the first 30 s.
4. * test_compare: Details > Thumbnail > Test & Compare: upload the 3 thumbnail variants (build thumbs/), and the
   2 alternative titles if title testing is offered: Costco Just Paid Out $13 Billion. Groceries Didn't Pay for It. / Costco's $1.50 Hot Dog Explains Its $13 Billion Check.
5. pinned_comment: after golive.py posts the comment, open Comments, find it, three dots > Pin.
6. ad_breaks (only once the channel is in YPP): Details > Monetization > Ad breaks: mid-rolls at the chapter
   starts only (0:49, 1:33, 3:01, 3:39, 5:02, 6:22, 7:09, 7:48, 8:38, 9:52); none inside a sentence.
7. settings_once: Details > Show more: Allow automatic chapters OFF (ours are written), Featured places OFF,
   Automatic concepts OFF, Allow embedding ON, Publish to subscriptions feed and notify ON,
   Shorts remixing ON (free reach), Comments ON with "Hold potentially inappropriate for review".
