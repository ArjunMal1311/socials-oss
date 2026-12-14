# Accounts to learn from

A profile lists the Instagram accounts it learns from (`targets:` in the profile file, or `socials utils <p> targets add`).
Each refresh pays Apify to fetch some of them, so the list that actually gets fetched is chosen.

## The fetch list

`InstagramTargetsStorage.get_fetch_list`, capped at `max_active_targets` (profile settings, default 100):

- accounts added in the last 30 days (their trial), and
- accounts whose posts led to ideas in the last 90 days that you did not skip.

Accounts behind ideas you marked useful come first; ties go to the account fetched longest ago. An account that stops
producing drops off the list on its own and comes back the moment one of its posts leads to an idea. Nothing is deleted.

    socials utils <p> targets                     # the fetch list and every tracked account
    socials utils <p> targets add <user> [...]    # track it (starts a 30-day trial; re-enables a removed one)
    socials utils <p> targets remove <user> [...] # stop fetching it (the row is kept)
    socials utils <p> targets find "<phrase>" [...] # search Instagram reels for accounts to learn from

**Starting from zero.** A new profile can have no accounts (`targets:` empty). `targets find` runs one Instagram reel
search per phrase on Apify (about $0.02 each), groups the reels with `--min-plays` (default 10,000) from the last 120
days by account, and lists the accounts with the most hits first, with their best reel. It adds nothing: open a few,
then `targets add` the ones that post what you want to make.

**Give accounts time.** A few fetches without ideas is too little to judge: even accounts that turn out productive often
take several strong posts before one becomes an idea. Let the 30-day trial run instead of pruning by hand.

## The refresh

`socials utils <p> refresh` starts Apify's `instagram-profile-scraper` on the fetch list (`--dry-run` shows the accounts
and the estimated cost first). Then it keeps only posts that are new, by a tracked account, younger than
`--max-post-age-days` (default 3; 30 on a profile's first run) and that clear the bar in `utils/source_quality.py`:

- 1,000+ likes (`min_post_likes`), or
- 1.5x the author's median views (`min_reach_multiple`) with at least 200 likes, or, when likes are hidden, enough views;
- `min_post_views` adds a views floor on top.

Only after the posts are saved are the accounts marked fetched. A run you already have can be ingested with
`socials utils <p> profiling apify-refresh --from-file <dataset.json>`.

## Apify credit

One `APIFY_TOKEN`. Before a run, `apify_runs.get_token()` checks the account's credit for this month and refuses to start
below `APIFY_MIN_CREDIT_USD` (default $0.30); the refresh then exits with code 2. A refresh of 100 accounts costs about
$0.25. `python -m socials.apify.apify_runs credits` shows usage.
