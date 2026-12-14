# pipeline: what to make

| Folder | Stage | Entry point |
|---|---|---|
| `refresh/` | fetch the fetch list with Apify, save strong new posts | `apify_fetch.py` (`utils <p> refresh`), `profiling.py` (`--from-file`) |
| `targets/` | see / add / remove the accounts a profile learns from | `manage.py` (`utils <p> targets`) |
| `learn/` | one learning per strong post: why it worked | `learning.py` → `instagram_learning.process_instagram_learning` |
| `ideas/` | top up the idea stock; your useful/skip verdicts steer it | `idea_generator.py`, `review.py`, `stock.py`, `checks.py` |
| `script/` | store scripts the `write-script` skill writes (and the older generator) | `save_skill_script.py`, `script_generator.py` |
| `analyze/` | audit the creator's own posts (talking-head and silent-visual rule sets) | `cli.py` (`instagram <p> analyze`) |
| `prompts/`, `context/`, `research/` | prompt text, creator context, topic scan | |

Flow and rules: `docs/how-it-works.md` (rules: `docs/design-rules.md`). Rules that must not break:

* **A "done" marker is written only after the write it records succeeded.** A learning counts as done only when its
  database push worked; a batch's learnings are marked reviewed only after its ideas were saved, and only when the
  model judged them (an empty answer leaves them for the next run, and is not a failure).
* **Every idea and script carries a share block** (`ideas/share_reason.py`); ideas without one are not saved.
* **Script graph only:** `script/graph.py` nodes call `sg.<name>` (the `script_generator` module) so tests can patch
  them, and `script_generator` imports the graph inside its entry function; do not move either import.
