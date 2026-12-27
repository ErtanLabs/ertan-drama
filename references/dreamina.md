# Working with Dreamina

Commands use `dreamina-novel`. Read `dreamina-novel <command> --help` when a flag fails instead of guessing.

## One paid run, step by step

```bash
drama.py nodes ep01.json --stage clips --out nodes/clips.json                  # 1. write the file, it prints the card names
dreamina-novel node batch --input-file nodes/clips.json -j                      # 2. create and arrange cards, free
dreamina-novel credit estimate --key E01-happywan/A --key E01-happywan/B -j     # 3. price of the real cards
# 4. show the list and the total, wait for a yes
dreamina-novel node run --key E01-happywan/A --key E01-happywan/B --wait 480 --out out/E01-happywan/ -j
dreamina-novel node result --key E01-happywan/A --key E01-happywan/B --wait 480 --out out/E01-happywan/ -j   # 5. if it is still running
```

- Read `data.items[].status`. The top-level `success` only means the command worked.
- `running` or `SUBMISSION_UNKNOWN`: use `node result`, never `node run`.
- `failed`: read the error and change something before trying again. Tell the person whether credits came back.
- Save into the folder that matches the key: `cast/june-face` goes to `out/cast/`, `E01-happywan/A` to `out/E01-happywan/`. The board looks there.

## Models

Checked on 25 December 2026 with `dreamina-novel model describe`. Prices change, so `drama.py cost` always asks Dreamina.

| Model | Length | Resolution | Picture references | Good for |
|---|---|---|---:|---|
| `seedream_5.5` | picture | 1.5K, 2K, 3K | 10 | Sheets |
| `happywan` | 2 to 45s | 480p to 1080p | 50 | Default for clips |
| `Seedance_2.6` | 4 to 30s | 720p to 4K | 30 | Comparing, or a difficult clip |
| `Seedance_2.6_flash` | 4 to 30s | 480p to 1080p | 10 | Cheap experiments |

Estimates from 26 December 2026 for one 15-second clip:

| Model | 720p | 1080p |
|---|---:|---:|
| `happywan` | 1,140 | 2,205 |
| `Seedance_2.6` | 1,665 | 6,915 |

Compare models only with the same prompt, references, length and resolution. Otherwise you are comparing settings.

## References in prompts

A reference is `alias=node:<key>`, `alias=file:<path>` or `alias=https://...`, and the prompt mentions it as `{{alias}}`. The script handles this. When editing by hand, every alias needs to appear in both places. First and last frames cannot be combined with references.

`node batch` refuses the whole file if one card points at a picture that has not been generated. `drama.py nodes` avoids this by holding such cards back. To use an existing picture without paying again, create its card with `assetId` instead of a prompt.

## Canvas

`drama.py nodes` writes the groups with every file and moves all cards of the series to their fixed place, so the canvas looks the same after every step. It ignores cards it did not name. To tidy one group by hand, use `dreamina-novel group arrange --name "Cast" --columns 3 --key ...`. A group then holds exactly the cards you list, so list all of them.
