# Episode files

One series file is shared by all episodes. Each episode has its own file. See `examples/wrong-number/` for a complete pair.

`check` names every required field that is missing. Fields marked *optional* below can be left out.

## series.json

- `title`, `premise`, `model` (`happywan` by default).
- `look.photo`: camera, lens, grain. `look.light`: palette and light. These go into every prompt, so keep them short.
- `cast.<id>`: `name`, `age` (18 or older), `body`, `face`, `acting` (*optional*), `outfits` (`name: description`).
  - A good `face` has three things that make this person recognizable, such as a small scar or a crooked nose. "Beautiful woman" gives you a different woman every time.
  - A changed outfit is written as `"stained": {"base": "suit", "change": "a large brown coffee stain on his left chest"}`. It gets its own sheet, made from the base sheet. Say on which side of the picture the change is.
  - `outfits` need color, material and shoes. Put things a person always carries, such as a bag, here too.
  - `acting` is sent with every clip, so describe what the camera sees: "looks away before answering", not "is a liar".
  - `stills` (*optional*): pictures of the same face from other sides, as paths relative to the series file.
- `places.<id>`: `name` and `desc` with walls, main furniture and the light source. `part_of` (*optional*) names the main place this corner belongs to.
- `use` (*optional*): which version of a sheet is approved, for example `{"cast/june-face": "cast/june-face-v2"}`.
- `test`: who, outfit, seconds and action for the consistency test. Pick an action with a turn of the head.

## epNN.json

- `series`, `episode` (a number), `title`, `hook` (what makes a stranger stop), `cliffhanger` (the question left open).
- `resolution`, `model` (*optional*): defaults are `720p` and the series model.
- `carry` (*optional*): what is still true from the last episode. Copy `state_at_end` from the `check` output of that episode.
- `clips`: each clip is one generation in one place. Dreamina makes all of its shots together.
  - `id`, `place`, `time`, `wear` (`{person: outfit}`), `start` (who stands where, who holds what). Say "on the left of the frame", not "on the left".
  - `light` (*optional*): the light in this scene. Use it when a lamp is off or it is another time of day than on the place sheet.
  - `clear`: people whose carried state ends before this clip, for example after changing clothes. This clears everything about them.
  - `shots`:

| Field | Meaning |
|---|---|
| `id`, `sec` | Name and length. The seconds of a clip must add up to a whole number |
| `frame` | Shot size and angle |
| `cast` | Only the people visible in this shot |
| `action` | One thing the camera can see. Not "she feels guilty" but "she looks at the stain and closes her eyes" |
| `eyes` | Who looks and points where, for example "he looks and points to the right of the frame, where nobody stands yet". Needed in every shot when the clip has two or more people. For someone who is not in the shot, give a side of the frame |
| `becomes` | The moment clothes change: `{"cole": "stained"}`. The new outfit sheet joins this clip, and later clips must wear it |
| `lines` | `who`, `text`, optional `tone`, `at` (seconds into the shot) |
| `change` | Something small that is not on the clothes and stays true afterwards: `{"june": {"ring": "a thin ring on her left hand"}}`. Later clips repeat it in words only, so use `becomes` for anything viewers can compare. Give the same name a new text to replace it, or `null` to end it. Show the moment it happens in `action` |
| `sound` | Real sounds only. Music comes in the edit |
| `card` | On-screen text added in the edit. Video models misspell text, and a lit phone fills up with invented messages, so write that the screen is one plain blank glow |

A line is spoken on camera unless it has `"how": "dub"`. Dub lines are recorded separately and laid over a shot where the mouth is not visible. If the speaker is in the picture, write in `action` what covers the mouth from the first frame to the last. If somebody else listens in the picture, write that their lips stay closed. Extra dub fields: `file` (reuse one recording), `from` and `for` (which part of it, in seconds), `fx: "phone"`.

## Pace

- Start inside the event. Someone speaks or something breaks in the first 2 seconds.
- 45 to 75 seconds for an episode, 2 to 5 seconds for most shots.
- 60 to 120 words per minute overall. Comedy sits near the top, quiet scenes near the bottom. Seven popular dramas measured by ErtanLabs changed shot about every 3.3 seconds in their opening 90 seconds. Small sample, useful starting point.
- `check` allows 2.8 spoken words per second and leaves a little air.
- After an important line give the listener a shot of their own.
- The last shot asks a question with a face or an object. Do not explain it in dialogue.
