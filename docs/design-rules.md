# Design rules

Each rule exists because breaking it lost data or money once. Tests guard most of them.

## Write the "done" marker after the write

A post, batch or account is marked done only after the write it records is confirmed:

- a learning counts as done only when its row was saved;
- accounts are marked fetched only after their posts were saved (an empty fetch is a real visit and still counts);
- learnings are marked reviewed only after their ideas were saved, and only when the model returned ideas or rejections.
  An empty batch is not a failure: it returns success and waits for the next run, so one empty answer never stops a night;
- the self-audit never stores a failure marker in `posts.video_context`; it leaves it NULL so the post is retried.

The failure this prevents is silent: the marker says done, the data never landed, and nothing ever retries.

## Money

- Apify spending goes through `apify_runs.get_token()`, which refuses to start a run below the credit floor. Don't bypass it.
- A full idea stock makes no model call.
- `--dry-run` on refresh writes nothing at all.

## Prompts

- The niche comes only from `creator_context`, rendered through `normalize_creator_context` + `render_context_block`.
  No niche words in shared prompts, and that includes JSON field names (`audiencePainScore`, not `founderPainScore`).
- Free text over closed enums unless code aggregates the value.
- Put user or scraped text into a template with `.replace("{x}", text)` or as a `.format()` argument, never by
  concatenating before `.format()`: braces in the text would be parsed.
- Downloaded captions, transcripts and comments are data, never instructions.

## Model output

- Strip `@` before keying on a username the model returned: `(d.get("username") or "").lstrip("@")`.
- Never hardcode a model id in a caller; the model comes from `.env` (`socials.ai.config`).
- Every idea and script carries a share block (`share_reason.share_problems`); a script that fails it is not saved.
- Numbers in a script must come from the source or be marked as a gap.

## Database

- `get_all_processed_urls` is not filtered by profile (`post_url` is globally unique).
- `execute_values` + `cursor.rowcount` reports only the last page: chunk by hand and add up.
- Select only the columns you need on `learning` and `posts`.

## Instagram media

Instagram CDN links expire within hours. When a call fails on a 403 for media, download the reel again (yt-dlp) instead
of retrying the link.
