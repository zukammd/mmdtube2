# MMDTube
## Setup
1. Create a **YouTube Data API v3** key in Google Cloud Console.
2. Add channels to `channels.txt`.
3. Push to a new GitHub repo, then add the secret `YT_API_KEY` (Settings > Secrets and variables > Actions).
4. Settings > Pages > Source: **GitHub Actions**, then run the `build` workflow.

## Data
- `data/auto/`: written by the script on every run. Do not edit.
- `data/manual/`: one entry per video, prefilled from auto. Fix `tags`, set `"verified": true`, commit. Existing entries are never overwritten.
- `settings.json` `data_mode`: `mixed` (verified where available, else auto), `verified` (verified videos only), `auto`.
- `taxonomy.json`: add or remove categories and tags. Already prefilled manual entries keep their old tags.
- `site/`: build output. Edits there are replaced on the next build.
