# Your Instagram account: Insights, posting, comment DMs

All of this is optional. The rest of socials needs no Instagram login. It uses Instagram's official API with a token you
make yourself; there is no browser automation and nobody else holds your token.

## 1. Get a token

You need a professional (creator or business) Instagram account and a free Meta developer account.

1. At [developers.facebook.com](https://developers.facebook.com/apps) create an app and add the **Instagram** product.
2. Open **API setup with Instagram login** and add your account. Give it the permissions `instagram_business_basic`,
   `instagram_business_manage_insights` (for the numbers) and `instagram_business_content_publish` (only for posting).
3. Press **Generate token**. The number shown under the account is your user id.
4. Add both to `.env`, with your profile slug in capitals and every other character as `_`. For the profile `my-niche`:

```
IG_ACCESS_TOKEN_MY_NICHE=...
IG_USER_ID_MY_NICHE=...
```

Each profile has its own pair and there is no default, so one profile can never post to another's account. The token is
copied to `~/.config/socials/instagram/` (readable only by you) and refreshed there when it is a week old. Leave socials
unused for 60 days and the token expires: generate a new one. `INSTAGRAM_AUTH_DIR` moves that folder.

Check it: `uv run socials instagram my-niche publish check`

## 2. Insights in the tracking log

`uv run socials utils <p> tracking sync` fills the log with each reel's views, reach, likes, comments, shares, saves, skip
rate and average watch time, and adds reels from the last 90 days that are not in it. `tracking summary` does this first
by itself when the profile has a token (`--no-sync` skips it). Follows gained are not in the API: type those in with
`tracking add <url> --follows N`.

## 3. Post a reel

Put the finished video in `reports/publish/<profile>/` with a `.post.json` of the same name:

```
reports/publish/my-niche/pasta-swap.mp4
reports/publish/my-niche/pasta-swap.post.json
```

```json
{"post_as": "trial", "label": "pasta-swap", "caption": "The one swap that fixed my pasta.",
 "idea": "1a2b3c4d", "style": "talking_head", "keyword": "PASTA", "link": "https://example.com/recipe"}
```

| `post_as` | What happens |
|---|---|
| `main` | a normal reel, shown to your followers |
| `trial` | a trial reel: people who don't follow you see it, and you share it to everyone from the app if you like it |
| `trial_auto` | a trial reel Instagram shares to everyone by itself if it does well |

`caption`, `label` and `post_as` are required; `thumb_offset_ms` picks the cover frame. If Instagram refuses a trial
(not every account has them), the reel fails; it is never posted as a normal reel instead.

```bash
uv run socials instagram my-niche publish run                     # lists what would go up; posts nothing
uv run socials instagram my-niche publish run --name pasta-swap --yes   # posts it
```

Instagram fetches the video from a link, so the file is served for a minute through a temporary
[Cloudflare tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/)
(install `cloudflared`; no account needed). `--resumable` uploads the file directly instead. `publish test <file.mp4>`
tries an upload without posting anything. A posted reel is added to the tracking log. If a run is interrupted, run it again:
it finishes the same upload instead of posting twice. Posted one by hand? `publish mark <name> <reel-url>`.

## 4. "Comment PASTA and I'll send it"

This uses [SuperProfile](https://superprofile.bio), a separate service with its own account and terms, through Claude Code.

1. Connect your Instagram account in SuperProfile.
2. `claude mcp add --transport http superprofile https://mcp.superprofile.bio/mcp`, then `/mcp` in Claude Code to sign in.
3. After `publish run`: `publish autodm` makes a draft for each posted reel that has a `keyword` and a `link` (or `dm`, the
   full message). Missing ones come from the reel's saved script. `--dry-run` only shows them. Drafts send nothing.
4. `publish autodm --activate` turns the drafts on. From then on, people who comment the word get a real message.

A reel without a link is reported, never guessed.

## If a coding agent runs this for you

`--yes` and `--activate` need your yes to that exact post or message, each time.
