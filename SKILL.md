---
name: ertan-drama
description: Plan and produce a vertical AI micro drama on Dreamina, from story idea to finished episode with consistent characters, credit estimates, captions and a spending receipt. Use for /ertan-drama, "make a micro drama", "AI short drama series", "vertical drama episode", "keep my AI character consistent", or when someone wants to continue a series folder that has series.json and epNN.json files.
---

# ertan-drama

Take one person from "I have an idea" to a finished vertical episode. You write and plan, Dreamina makes the pictures and clips, and `scripts/drama.py` does the arithmetic so timing, continuity and cost are never guessed.

Talk to the person in their own language. Keep prompts and dialogue in English unless they want the series in another language.

## Rules that always hold

1. **Credits belong to the person.** Before every paid run show what will be made and the estimate, then wait for a clear yes. A yes covers that run only, not second tries or the next stage.
2. **Never submit twice.** If a run times out or its outcome is unknown, use `dreamina-novel node result`. Running `node run` again can charge twice.
3. **Original people and stories.** Every character is a fictional adult. Do not use the face or name of a real person, a celebrity lookalike, or characters, scenes and dialogue from an existing series.
4. **Look before you say it worked.** Open every sheet and watch frames from every clip. Report what is wrong with it, not only that it finished.
5. **Say what is planned and what is measured.** Estimates are estimates. The receipt comes from Dreamina's own ledger.
6. **Never delete or overwrite a take.** A second try gets a new name (`--take 2`) so the person can compare.

## Three rules for every clip

Most broken clips come from one of these. `check` warns about all three. Fix the warnings before showing a price, and tell the person which rule applied.

1. **Show it, do not describe it.** Whatever must look the same in several clips needs a picture. "A coffee stain" in words gives every clip its own stain. Make a changed outfit (`base` and `change`), and switch to it with `becomes`.
2. **Write who looks where.** Every shot in a clip with two or more people needs `eyes`: who looks at whom, who points where, on which side of the frame. Otherwise the wrong person gets introduced as the boss.
3. **If the voice comes from outside, cover the mouth.** When we hear someone who is in the picture but not speaking, write what hides the mouth for the whole shot: a folded arm, a mug, a view from behind.

## First run

Check these and fix only what is missing:

```bash
python --version          # 3.9 or newer
ffmpeg -version
dreamina-novel status -j  # must be signed in
```

If `dreamina-novel` is not installed, show the person Dreamina's own installer page and, after they agree, download the installer script, show them what it contains, and only then run it. Never pipe a remote script straight into a shell (`curl ... | bash`, `irm ... | iex`): the person should see what will run before it runs. If it is installed but not on the PATH, set `DREAMINA_NOVEL` to its full path for the script. If the person is not signed in, start `dreamina-novel login` and let them finish it themselves.

`drama.py` below means `python <this skill's folder>/scripts/drama.py`. Work in the person's own project folder, never inside the skill folder.

## The six stages

| Stage | What the person gets | Paid |
|---|---|---|
| 1. Story | Three ideas, then one season plan | No |
| 2. Script | `series.json`, `ep01.json`, a readable script, a full estimate | No |
| 3. Cast and places | Face sheets, outfit sheets, empty locations | Yes, small |
| 4. Consistency test | Proof of which reference type holds this face | Yes, optional |
| 5. Clips | The whole episode in 720p, reviewed | Yes, the largest cost |
| 6. Edit | Voices, captions, finished episode, board, receipt | No |

Stop at the end of each stage, show the result and ask one question. If the person says "just do it", keep going through the free stages and still stop before each paid one.

### 1. Story
Read [references/story.md](references/story.md). Offer three ideas that differ in conflict, and in setting unless the person already chose one, name the cheapest one to film, and recommend one. After they choose, write the season plan to `season.md`.

### 2. Script
Read [references/episode.md](references/episode.md) for the file format. Copy the shape of `examples/wrong-number/`, never its story. Then:

```bash
drama.py check ep01.json     # repeat until it prints READY
drama.py script ep01.json    # readable version for the person
drama.py cost ep01.json      # sheets + clips
drama.py board ep01.json     # visual page, refresh it after every stage
```

`check` finds arithmetic and continuity slips. It cannot tell whether a line is good, so read the script aloud once from start to end and fix anything a stranger would not follow.

### 3. Cast and places
Read [references/cast-and-places.md](references/cast-and-places.md) and [references/dreamina.md](references/dreamina.md). Bind the folder to a canvas once, then build, estimate, ask, run:

```bash
dreamina-novel init --title "<series title>"
drama.py nodes ep01.json --stage sheets --out nodes/sheets.json
dreamina-novel node batch --input-file nodes/sheets.json -j
```

`nodes` looks at the canvas first. It leaves finished cards alone and holds back a card whose reference picture does not exist yet, so run it again after approving the first sheets if it says something is waiting. The same file arranges the canvas into groups: Cast with one row per person, Places, and one row per episode and model. Do not place cards by hand.

### 4. Consistency test (optional)
Sheets are enough for normal scenes, so skip this unless the person wants proof or a scene shows the character turning away. A turnaround video sounds like the safest reference, but its seconds are billed on every clip that uses it. In one ErtanLabs test it cost 50% more per clip and the face looked the same. That was one try each, a hint and not proof. The steps are in `references/cast-and-places.md`.

### 5. Clips
```bash
drama.py nodes ep01.json --stage clips --out nodes/clips.json
```
Clips are made once, directly in 720p. That is enough for a vertical phone video, and the finished episode can be enlarged later. Do not suggest a low-resolution round first: a clip in another resolution is a new generation with new mistakes, so the draft has to be reviewed and paid for on top.

Before asking for the yes, read each prompt once against the three rules. Then review the clips with [references/review.md](references/review.md). Repair the smallest thing that is broken: trim first, then reuse a reaction shot, then make one clip again with `--only B --take 2`. Tell the person beforehand to keep some credits for one or two second tries.

To compare video models, add `--model Seedance_2.6`. Prompts, references, length and resolution stay the same, and every model gets its own row on the canvas.

### 6. Edit
Read [references/edit.md](references/edit.md) for recorded lines, captions and assembly. Finish with:

```bash
drama.py board ep01.json
drama.py receipt --out receipt.md   # run inside the project folder
```

## When someone comes back

Read `season.md`, `series.json`, the newest `epNN.json` and the `out/` folder, tell them in two sentences where they stopped, and continue from there. Do not remake sheets that already exist.
