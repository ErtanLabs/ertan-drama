# Edit

## Recorded lines

Record each dub line once with one voice per character, using any voice the person has the right to use. Name the files as written in the episode file. Without a `file` field the name is `<clip>-<shot>-<number>.wav`, for example `C-1-1.wav`.

Reusing one recording in two places is a strong trick for drama: the same sentence is heard live in one room and through a phone speaker in another. Put `"fx": "phone"` on the second use.

After recording, listen to the file and update `from`, `for` and `at` with the real times. Planned times are never exactly right.

## Assemble

`compose` and `mix` keep earlier files. Use a new name for each version.

```bash
dreamina-novel compose out/E01-happywan/A.mp4 out/E01-happywan/B.mp4 --size 1080x1920 --seams-sheet review/seams.png --out edit/E01-picture.mp4 -j
drama.py mix ep01.json --video edit/E01-picture.mp4 --dubs voice/ --out edit/E01-sound.mp4
drama.py srt ep01.json --out edit/E01.srt     # also writes E01.cards.srt when there are cards
dreamina-novel compose edit/E01-sound.mp4 --srt edit/E01.srt --cards edit/E01.cards.srt --sub-margin 22 --out edit/E01-v1.mp4 -j
```

If you trimmed a clip, change the shot lengths in a copy of the episode file before making captions, or every later caption will be late.

Captions use the planned timing. Watch the episode and correct each line to the moment it is spoken. Keep them above the bottom fifth of the frame, where vertical apps place their buttons.

Clips are 720p and `compose` writes 1080x1920. If the person wants 4K, enlarge the assembled episode before adding captions, then burn the captions into the large version so the letters stay sharp.

## Music

Add music last, keep it under the voices, and leave the final reaction almost silent. Use music the person is licensed to use and note where it came from.

## Before calling it finished

- Watch it once on a phone with sound and once muted.
- Is it clear in the first 2 seconds what went wrong?
- Can someone who knows nothing repeat the story in one sentence?
- Is the video 9:16, are the captions correct, does the sound clip anywhere?
- Mark the video as AI-made where the platform asks for it.
