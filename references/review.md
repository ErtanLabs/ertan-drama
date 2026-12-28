# Review the clips

Make a contact sheet, then watch every clip once with sound and once without:

```bash
dreamina-novel frames out/E01-happywan/ --every 1 --detect-subs --sheet review/E01.png -j
```

Then ask the person to watch the episode once for the story. A clip can pass every line below and still introduce the wrong person as the boss.

Go through each clip in this order:

1. **People:** same face, hair and marks as the sheet? Is anyone in the picture twice? Compare the clip's first, middle and last frames against the face sheet side by side, at a similar angle where possible, and grade identity drift: **pass** (same person), **minor** (hair or marks shift, still recognisable — usually fine in wide or fast shots), **major** (a stranger would say a different person — repair before delivery, especially in close-ups). Put the grade in the review table so a second take can be compared against the first instead of judged from memory.
2. **Hands and bodies:** fingers, walking, sitting, doors.
3. **Carried state:** stain, ring, bag, phone color, which hand.
4. **Eyes and hands:** when two people talk, do they look toward each other across the cut? Does a pointing hand point at the right person?
5. **Place:** same windows, lamps and time of day as the place sheet?
6. **Lines:** right person, right words, enough time, mouth closed when nobody speaks, mouth hidden when the voice is recorded?
7. **Seams:** last frame of a clip against the first frame of the next one.
8. **Unwanted extras:** music, captions, logos, split screens.

Write a table for the person: clip, second, problem, cheapest repair, cost of the repair. Mark each problem as "viewers will notice" or "only we notice".

## Repair in this order

1. Trim the bad second (free).
2. Cover it with a shot you already have, such as a reaction, hands or the window (free).
3. Move the line to a shot where the mouth is hidden and record it (small cost).
4. Generate one clip again with one change in its prompt: `drama.py nodes ep01.json --stage clips --only B --take 2 --out nodes/B-v2.json`.
5. Split a difficult clip into two shorter ones.

Do not change three things at once, because then you cannot tell what helped. After two failed tries simplify the action instead of adding more words.

A repair is only proven when the new clip has been checked against the same list.
