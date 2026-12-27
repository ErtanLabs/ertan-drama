# Cast, places and the consistency test

## Sheets

`drama.py nodes ... --stage sheets` writes four kinds of picture:

- **Face sheet:** four views of one face, including a smile, because a face that was only seen calm often changes when it laughs.
- **Outfit sheet:** the clothes front and back with nobody inside. A second face in an outfit picture competes with the face sheet.
- **Changed outfit:** the same clothes after something happened to them, made from the first outfit sheet. Stains, tears and wet clothes belong here, not in the words of a clip.
- **Place sheet:** the empty location in one wide picture. Do not ask for a second panel from the other side: in our test the model returned a mirrored copy of the same room.

Review a sheet before using it. Reject it if the four faces look like siblings, if the scar or mole changes side, if the outfit differs front to back, if a changed outfit differs in anything except the change, or if there is readable text. Everything wrong here is repeated in every clip.

Places with `part_of` and changed outfits use another sheet as a reference. Make and approve that one first, then run the same `nodes` command again.

To redo one sheet, change its description and add `"use": {"cast/june-face": "cast/june-face-v2"}` to `series.json`. Build the sheets again and run only the new key. Every clip now points at the new version. Remove the entry to go back to the first one.

## Is a turnaround worth it?

Dreamina bills the seconds of a reference video together with the seconds you make. Estimates from 25 December 2026 for HappyWan at 480p, 8 seconds:

| References | Estimate |
|---|---:|
| No reference video | 280 |
| One 6-second turnaround | 490 |
| Two turnarounds, 12 seconds in total | 700 |

The same rule applies in 1080p. So a turnaround has to earn its price on every clip. A cheaper idea is to make it once, take four still frames from it and use those as pictures. The test tells you which one works for this face.

## Run the test

1. Make the turnaround after the sheets are approved (`--stage turn`), then download it to `out/cast/`.
2. Take stills from it for free:
   ```bash
   dreamina-novel frames out/cast/june-turn.mp4 --at 0.2,1.2,2.2,3.2 --out out/cast/june-stills/
   ```
3. Build the test (`--stage test --tries 3`). It films the same action with words only, sheets, sheets plus stills, and sheets plus the turnaround video.
4. Estimate, ask, run.
5. Put all clips on one contact sheet:
   ```bash
   dreamina-novel frames out/test/ --at 1,4,7 --sheet review/test.png
   ```
6. Hide which condition is which, score each clip from 0 to 2 for face, hair, outfit and distinguishing marks, then reveal the names.

Three tries per condition show a tendency, not a law. Say so when you report it. If sheets alone score the same as the video, use the sheets and tell the person how much that saves.

Clips use sheets only. If the stills win, list them under `stills` for that person in `series.json` and every clip will use them.
