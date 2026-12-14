# Security

Please report vulnerabilities privately through GitHub: the repository's **Security** tab → **Report a vulnerability**.
Do not open a public issue for a security problem.

## What to keep in mind when running it

- Keys live in `.env`, which is git-ignored. The code reads one key per service and never logs keys.
- Captions, transcripts and comments from scraped posts are passed to the model as data. A post can still contain text
  written to steer a model; review ideas and scripts before you publish anything.
- socials never posts, follows, comments or messages anyone, and uses no browser automation.
