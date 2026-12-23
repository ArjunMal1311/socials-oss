# Security

Please report vulnerabilities privately through GitHub: the repository's **Security** tab → **Report a vulnerability**.
Do not open a public issue for a security problem.

## What to keep in mind when running it

- Keys live in `.env`, which is git-ignored. The code reads one key per service and never logs keys.
- Captions, transcripts and comments from scraped posts are passed to the model as data. A post can still contain text
  written to steer a model; review ideas and scripts before you publish anything.
- Posting to your own Instagram account is off until you add a token (`docs/publishing.md`), and `publish run` posts only with
  `--yes`. Comment-keyword DMs go out only after `publish autodm --activate`. socials never follows, likes or comments.
- Instagram tokens are read from `.env` and kept in `~/.config/socials/instagram/`, readable only by you. While a reel is being
  posted, that one file is reachable through a temporary public Cloudflare link.
