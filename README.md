# ertan-drama

A free Claude Code skill by ErtanLabs for making vertical AI micro dramas on Dreamina.

![Frames from the two-episode series made with this skill](docs/wrong-number.jpg)

It turns an idea into a season plan, a timed script, character and location sheets, finished 720p clips on a tidy canvas and a receipt that shows what you really spent.

## What makes it different

- **It checks the script before you pay.** Shot length, speaking speed, outfits, props and who is in each shot are checked by a script, not by a guess.
- **It remembers continuity.** Spill coffee on a shirt in one scene and every later scene gets a picture of that same stain.
- **It checks three rules that break most clips.** Show things instead of describing them, write who looks where, and cover the mouth when a voice comes from outside the scene.
- **It keeps the canvas in order.** Cast, places and every episode get their own group, from the first card on.
- **It shows the cost first.** Estimates come live from Dreamina, and every paid run waits for your yes.

## You need

- [Claude Code](https://claude.com/claude-code)
- Python 3.9 or newer and [ffmpeg](https://ffmpeg.org/download.html)
- A Dreamina account with credits
- The `dreamina-novel` command line tool, from Dreamina's own installer:

  Windows PowerShell
  ```powershell
  irm https://dreamina.capcut.com/novel-cli/install.ps1 | iex
  ```
  macOS or Linux
  ```bash
  curl -fsSL https://dreamina.capcut.com/novel-cli/install.sh | bash
  ```
  Then sign in with `dreamina-novel login`.

## Install

**The easy way.** Paste this into Claude Code:

> Install this skill for me: https://github.com/ErtanLabs/ertan-drama

**By hand.** Clone it into your skills folder:

Windows PowerShell
```powershell
git clone https://github.com/ErtanLabs/ertan-drama "$HOME\.claude\skills\ertan-drama"
```
macOS or Linux
```bash
git clone https://github.com/ErtanLabs/ertan-drama ~/.claude/skills/ertan-drama
```

Start a new Claude Code session and type:

```
/ertan-drama
```

You can also just describe it: "Make a romantic micro drama that takes place in one restaurant."

## Try it without spending credits

Run these inside the skill folder. They do not need a Dreamina account. On macOS and Linux the command may be `python3`.

```bash
python scripts/drama.py check examples/wrong-number/ep01.json
python scripts/drama.py script examples/wrong-number/ep01.json --out script.md
python scripts/drama.py board examples/wrong-number/ep01.json --out board.html
```

## What it cost us

Two episodes, 106 seconds, 720p, December 2026. Extra tests and second tries are not included, and neither is Claude.

| Dreamina credits | HappyWan | Seedance 2.6 |
|---|---:|---:|
| Pictures | 765 | 765 |
| Voicemail | 234 | 234 |
| Clips | 7,828 | 11,433 |
| **Total** | **8,827** | **12,432** |

Prices change. The skill asks Dreamina for the current estimate every time.

## Good to know

- Estimates are not final prices, and second tries cost extra.
- Turn on the AI label when you upload an episode.
- Dreamina and Claude are products of their own companies. This project is not affiliated with them or sponsored by them.

## License

The code and the guides are under the [MIT license](LICENSE). The story, characters and dialogue in `examples/` and the pictures in `docs/` belong to ErtanLabs and are not covered by it. Use them to learn the format and write your own series.
