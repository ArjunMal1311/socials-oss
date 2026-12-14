# Database

A local SQLite file by default: `data/socials.db` (or the path in `SOCIALS_DB_PATH`). Nothing to install or start.
Set `POSTGRES_DB` to a full `postgresql://` URL to use Postgres instead, for example to run several profiles' jobs in
parallel (SQLite takes one writer at a time) or to share the data between machines (`docker compose --profile postgres up -d db`
starts one).

`socials db init` creates every table, and each storage class in `src/socials/db/` creates its own table and missing
columns on first use, so there are no migrations to run. The SQL is written for Postgres; `src/socials/db/sqlite_compat.py`
translates it for SQLite (placeholders, casts, `NOW()` and intervals, `= ANY(list)`, the median, JSON and dates).
Moving between the two is not automatic: a new `POSTGRES_DB` starts empty.

| Table | One row per | Main columns |
|---|---|---|
| `creators` | profile | `slug`, `handle`, `properties` (settings, JSON), `prompts` (`creator_context`, `learning_prompt`) |
| `accounts` | Instagram account you learn from | `username`, `bio`, `last_scouted_at` |
| `creator_targets` | profile x account | `profile_slug`, `username`, `created_at` (trial start), `disabled` |
| `posts` | fetched post (yours or a tracked account's) | `post_url`, `author_handle`, likes, comments, views, `views_multiple`, media urls, `posted_at`, `video_context` |
| `learning` | learned post | `post_url`, `learned_for`, `short_explanation`, `long_explanation`, `video_breakdown`, `tool_data`, `raw_data` |
| `learning_reviews` | profile x learning judged by the ideas step | `profile_slug`, `learning_id`, `reviewed_at` |
| `ideas` | idea | `profile_slug`, `learning_id`, `core_topic`, `hook_draft`, `share`, `scores`, `total_score`, `status` |
| `scripts` | script | `idea_id`, `verbal_hook`, `written_hook`, `script_beats`, `caption`, `quality_checklist` |
| `instagram_niche_brain` | version of a profile's trend summary | `profile_slug`, `version`, `trends` |
| `creator_profile_analyses` | self-audit | `per_video`, `profile_patterns`, `top_3_improvements`, `profile_verdict` |

Idea `status`: `new` → `accepted` (useful) / `rejected` (skip) → `scripted` → `posted`.

`post_url` is unique across the whole table, so a post learned for one profile is never learned again for another;
deduplication deliberately ignores the profile.

`learning.raw_data` holds the whole scraped payload and is large: select the columns you need
(`select_data(columns=[...])`), never `SELECT *` on `learning` or `posts`.

Timestamp columns are not uniform: most are `TIMESTAMP` without a time zone, a few are `timestamptz`. Check the column
type before comparing across tables.
