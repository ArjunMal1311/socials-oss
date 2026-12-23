<p align="center">
  <a href="https://socials.dibbly.xyz"><img src="docs/banner.png" alt="socials. Find what works. Film your version." width="100%"></a>
</p>

<p align="center">
  <a href="#your-first-video-about-5-minutes">First video</a> ·
  <a href="#video-skills">Video skills</a> ·
  <a href="#use-it-for-your-account">Set it up</a> ·
  <a href="docs/commands.md">Commands</a> ·
  <a href="https://socials.dibbly.xyz">Website</a>
</p>

Give Claude Code one clip of you talking and get a finished reel back. No clip? Start from a script, a topic or a few numbers.
Every editing style is a skill you can install on its own. socials also finds the reels that work in your niche and turns them into
scripts in your voice, so you know what to film next. Free, open source, and rendered on your computer.

## Your first video, about 5 minutes

```bash
mkdir my-first-reel && cd my-first-reel
npx skills add ArjunMal1311/socials-oss --skill graph -a claude-code -y
claude
```

Then type:

```
/graph Mar 200K, Apr 650K, Nov 1.5M, title "My followers"
```

You get a short chart video. It needs [Claude Code](https://code.claude.com), Node, ffmpeg and Chrome; no keys.

**What do you have?**

| You have | Ask for |
|---|---|
| A clip of you talking | [`filler-cut`](.claude/skills/filler-cut) to clean it, then [`bold-caption-edit`](.claude/skills/bold-caption-edit) |
| A script or voiceover, no camera | [`paper-story-film`](.claude/skills/paper-story-film) or [`stickman-video`](.claude/skills/stickman-video) |
| A topic | [`paper-collage`](.claude/skills/paper-collage) |
| Numbers | [`graph`](.claude/skills/graph) |
| A new account | [`account-warmup`](.claude/skills/account-warmup) |
| No idea what to post | [the whole loop](#use-it-for-your-account) |

**You need:** ffmpeg for everything, Node 22.19+ for most edits, Python 3.11+ and [uv](https://docs.astral.sh/uv/) for the loop. Tested on
Linux; Mac and Windows reports are welcome.

## The whole loop

| | |
|---|---|
| **1. Find** | It fetches new posts from the accounts you list and keeps the strong ones: 1,000+ likes, or 1.5x the account's usual views. |
| **2. Learn** | A model watches each one, as frames plus a timed transcript, and writes down why it worked. |
| **3. Script** | You get ranked ideas and mark them useful or skip. The next batch learns from that. Pick one and it writes the script. |
| **4. Make** | You film it, or skip the camera, and a video skill makes the edit. |
| **5. Check** | `reel-check` finds faults before you post, and your own numbers shape the next ideas. |

The model can be the coding agent you already use (Claude Code, Codex, Cursor, ...), with no model key.

## Try the loop without keys

```bash
git clone https://github.com/ArjunMal1311/socials-oss && cd socials-oss
uv sync                                 # Python 3.11+ and uv: https://docs.astral.sh/uv/
cp .env.example .env
uv run socials demo
```

`socials demo` runs the whole loop on made-up posts with a stand-in model: it creates the tables, loads a sample developer
profile, ingests six posts, writes the learnings, makes three ideas and a script, and ends with `socials demo ok`.
Nothing leaves your machine.

Or with Docker only: `docker compose run --rm app demo`.

## Video skills

Install one with `npx skills add ArjunMal1311/socials-oss --skill <name>`. Skills marked *Full repo* need the cloned repo, because
they use files outside their folder.

Each skill is a folder in `.claude/skills/`. Open Claude Code (or any agent that reads `SKILL.md` files) in this folder and
ask for one by name: "cut the fillers out of take.mp4", "make a stickman video of idea <idea-id> for my-niche". They render on
your machine with free tools (ffmpeg, faster-whisper, HyperFrames) unless the line says otherwise. Each `SKILL.md` says how to
set it up and run it.

<!-- skills:start (made by scripts/skills_readme.py, do not edit by hand) -->
**58 skills.** Every preview below was made with the skill under it.

### No camera needed

Start from a script or a voiceover.

<table>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/stickman-video"><img src="docs/previews/stickman-video.webp" width="190" alt="stickman-video example"></a><br><a href=".claude/skills/stickman-video"><b>stickman-video</b></a><br>A socials script as a voiced, captioned whiteboard video; every stick figure is drawn one stroke at a time. About $2 of agent tokens a video. <i>Full repo.</i></td>
<td width="25%" valign="top"><a href=".claude/skills/duo-explainer"><img src="docs/previews/duo-explainer.webp" width="190" alt="duo-explainer example"></a><br><a href=".claude/skills/duo-explainer"><b>duo-explainer</b></a><br>A faceless Q&amp;A reel: two cartoon characters ask and answer over gameplay, with real screenshots of the tool.</td>
<td width="25%" valign="top"><a href=".claude/skills/paper-story-film"><img src="docs/previews/paper-story-film.webp" width="190" alt="paper-story-film example"></a><br><a href=".claude/skills/paper-story-film"><b>paper-story-film</b></a><br>A voiceover as a documentary paper-collage film: public-domain cut-outs, torn-paper wipes, numbers counting up.</td>
<td width="25%" valign="top"><a href=".claude/skills/map-timeline"><img src="docs/previews/map-timeline.webp" width="190" alt="map-timeline example"></a><br><a href=".claude/skills/map-timeline"><b>map-timeline</b></a><br>A map, your pictures and a list of dates as a history reel: the camera flies in, the shot becomes a taped photo, a timeline draws itself. Attach your own map, pictures and sound, or try it with the public-domain ones included.</td>
</tr>
</table>

| Skill | What it does |
|---|---|
| [`map-documentary`](.claude/skills/map-documentary) | A script and its voiceover as a true-story map documentary: tilted satellite flyovers on the real site, rings and pins, a route drawn on a printed atlas, giant numbers counting up. |

### From your talking clip

Give it one clip of you talking and get the edit back.

| Skill | What it does |
|---|---|
| [`filler-cut`](.claude/skills/filler-cut) | Cuts ums, false starts and long pauses, with a report and a preview of every cut. |
| [`caption-pack`](.claude/skills/caption-pack) | Word-timed captions in six styles, chosen per beat. |
| [`overlay-fx`](.claude/skills/overlay-fx) | Six effects drawn around you: a search bar that types, logos that land, a mind map, the real page behind your head, lyric captions, a wall of your videos. |
| [`storyboard-edit`](.claude/skills/storyboard-edit) | Plans the whole edit line by line on a storyboard. You approve it, then it renders. |
| [`bold-caption-edit`](.claude/skills/bold-caption-edit) | Every pause cut, big captions 1-3 words at a time, punch-ins, a sound on every key word. |
| [`big-word-edit`](.claude/skills/big-word-edit) | One huge key word per phrase behind your head, punch-ins, whip blurs. |
| [`slam-word-edit`](.claude/skills/slam-word-edit) | The room goes dark, a neon word slams in behind you on every beat. |
| [`extrude-title-edit`](.claude/skills/extrude-title-edit) | Key words land as huge 3D titles, numbers count up. |
| [`gold-karaoke-edit`](.claude/skills/gold-karaoke-edit) | Warm gold edit whose look changes every beat, karaoke captions. |
| [`paper-explainer`](.claude/skills/paper-explainer) | Your clip on cream paper, words underlined and circled by hand. |
| [`glass-card-edit`](.claude/skills/glass-card-edit) | Wine-red studio backdrop, glass phone card behind your head. |
| [`glass-ribbon-edit`](.claude/skills/glass-ribbon-edit) | Violet room, a glowing glass ribbon behind you, a card that ticks as you talk. |
| [`layer-edit`](.claude/skills/layer-edit) | Chrome word behind your head, wave, radar and gauge graphics in your room. |
| [`lime-script-edit`](.claude/skills/lime-script-edit) | Dark cinematic look, lime captions, retro pop-up windows. |
| [`pill-caption-edit`](.claude/skills/pill-caption-edit) | Terracotta documentary look, caption blocks that build word by word. |
| [`podcast-graph-edit`](.claude/skills/podcast-graph-edit) | Clean podcast look with chart scenes and a name lower third. |
| [`numbered-list-edit`](.claude/skills/numbered-list-edit) | A list in your clip becomes Number One / Two / Three scenes. |
| [`split-tool-edit`](.claude/skills/split-tool-edit) | A tool tutorial: you below, the tool's page on top, its lines highlighted as you say them. |
| [`sticky-note-edit`](.claude/skills/sticky-note-edit) | Sticky notes slap on around you as each fact is said. |
| [`poster-collage`](.claude/skills/poster-collage) | You cut out in front of a new 1980s poster on every line. |
| [`grade-match`](.claude/skills/grade-match) | Any clip graded to the look of a reference image or reel, with a `.cube` LUT you can reuse. |

### A topic as a scene

Type a topic. Get a designed scene of 6 or 7 seconds, drawn in code.

<table>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/paper-collage"><img src="docs/previews/paper-collage.webp" width="190" alt="paper-collage example"></a><br><a href=".claude/skills/paper-collage"><b>paper-collage</b></a><br>A torn-paper photo collage: one big cut-out, a serif headline behind it, three fact tags.</td>
<td width="25%" valign="top"><a href=".claude/skills/flat-glow"><img src="docs/previews/flat-glow.webp" width="190" alt="flat-glow example"></a><br><a href=".claude/skills/flat-glow"><b>flat-glow</b></a><br>Glowing flat shapes on deep purple: cause and effect in three steps, light running between them.</td>
<td width="25%" valign="top"><a href=".claude/skills/storybook"><img src="docs/previews/storybook.webp" width="190" alt="storybook example"></a><br><a href=".claude/skills/storybook"><b>storybook</b></a><br>A hand-painted scene that starts on a detail and pulls back, with captions on torn paper.</td>
<td width="25%" valign="top"><a href=".claude/skills/type-it-reel"><img src="docs/previews/type-it-reel.webp" width="190" alt="type-it-reel example"></a><br><a href=".claude/skills/type-it-reel"><b>type-it-reel</b></a><br>A finished reel from those scenes: a phone types the command, the scene fills the screen, a comment card closes it. Voice, effects and music from ElevenLabs (your own key). <i>Full repo.</i></td>
</tr>
</table>

### A short animation from one line

Silent clips of 5 or 6 seconds to drop into a reel. No paid API.

<table>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/graph"><img src="docs/previews/graph.webp" width="190" alt="graph example"></a><br><a href=".claude/skills/graph"><b>graph</b></a><br>Your numbers as a chart that builds itself.<br><sub>by <a href="https://github.com/maverickmaltin/claude-animate-skills">Maverick Maltin</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/stick-figure"><img src="docs/previews/stick-figure.webp" width="190" alt="stick-figure example"></a><br><a href=".claude/skills/stick-figure"><b>stick-figure</b></a><br>A question acted out by stick figures, with speech bubbles.<br><sub>by <a href="https://github.com/maverickmaltin/claude-animate-skills">Maverick Maltin</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/minimal-graphics"><img src="docs/previews/minimal-graphics.webp" width="190" alt="minimal-graphics example"></a><br><a href=".claude/skills/minimal-graphics"><b>minimal-graphics</b></a><br>An idea shown with a few dots and shapes: spread, flow, cycle, converge or compare.<br><sub>by <a href="https://github.com/maverickmaltin/claude-animate-skills">Maverick Maltin</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/breakdown"><img src="docs/previews/breakdown.webp" width="190" alt="breakdown example"></a><br><a href=".claude/skills/breakdown"><b>breakdown</b></a><br>A product turning in 3D, pulled apart, every part labelled.<br><sub>by <a href="https://github.com/maverickmaltin/claude-animate-skills">Maverick Maltin</a></sub></td>
</tr>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/map-route"><img src="docs/previews/map-route.webp" width="190" alt="map-route example"></a><br><a href=".claude/skills/map-route"><b>map-route</b></a><br>Two places on a 3D map with the real route drawing itself (needs internet).<br><sub>by <a href="https://github.com/maverickmaltin/claude-animate-skills">Maverick Maltin</a></sub></td>
</tr>
</table>

### A look you know, from one line

Silent clips of 4 or 5 seconds, drawn in code. Run `bash .claude/kit/setup.sh` once first: these share `.claude/kit`, so copy that folder too if you take one elsewhere.

<table>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/ps2"><img src="docs/previews/ps2.webp" width="190" alt="ps2 example"></a><br><a href=".claude/skills/ps2"><b>ps2</b></a><br>A 2000s open-world chase: wet neon streets, wanted stars, a gold title. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/sims"><img src="docs/previews/sims.webp" width="190" alt="sims example"></a><br><a href=".claude/skills/sims"><b>sims</b></a><br>A life-sim kitchen going wrong, need bars dropping. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/roblox"><img src="docs/previews/roblox.webp" width="190" alt="roblox example"></a><br><a href=".claude/skills/roblox"><b>roblox</b></a><br>A blocky classroom where the floor turns to lava. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/minecraft"><img src="docs/previews/minecraft.webp" width="190" alt="minecraft example"></a><br><a href=".claude/skills/minecraft"><b>minecraft</b></a><br>A house building itself block by block. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
</tr>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/low-poly"><img src="docs/previews/low-poly.webp" width="190" alt="low-poly example"></a><br><a href=".claude/skills/low-poly"><b>low-poly</b></a><br>A PS1-era station scene: a dog waits, a train passes, snow falls. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/kurzgesagt"><img src="docs/previews/kurzgesagt.webp" width="190" alt="kurzgesagt example"></a><br><a href=".claude/skills/kurzgesagt"><b>kurzgesagt</b></a><br>A flat-vector space question with a payoff tag. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/vox"><img src="docs/previews/vox.webp" width="190" alt="vox example"></a><br><a href=".claude/skills/vox"><b>vox</b></a><br>A paper-map explainer with a pop-up headline and a marker swipe. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/anthropic"><img src="docs/previews/anthropic.webp" width="190" alt="anthropic example"></a><br><a href=".claude/skills/anthropic"><b>anthropic</b></a><br>One locked horizon while whole worlds cut around it. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
</tr>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/dan-koe"><img src="docs/previews/dan-koe.webp" width="190" alt="dan-koe example"></a><br><a href=".claude/skills/dan-koe"><b>dan-koe</b></a><br>One white dot growing into a branching tree on black. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/zach-d-films"><img src="docs/previews/zach-d-films.webp" width="190" alt="zach-d-films example"></a><br><a href=".claude/skills/zach-d-films"><b>zach-d-films</b></a><br>A 3D cartoon "what if" short with captions timed to your voiceover. <i>Full repo.</i><br><sub>by <a href="https://github.com/artemnovitckii/claude-animation-skills">Artem Novitckii</a></sub></td>
</tr>
</table>

The flat ones render in seconds. The 3D ones took 2 to 5 minutes on a laptop without GPU rendering, `anthropic` and `vox` 12 to 20. Add `--snap 1.5,3` to see frames first. They are named after the looks they make and are not affiliated with or endorsed by any of those games, companies or people.

### Animate anything in code

For characters, pixel art, maths and short films.

<table>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/rossark-motion-skill"><img src="docs/previews/rossark-motion-skill.webp" width="190" alt="rossark-motion-skill example"></a><br><a href=".claude/skills/rossark-motion-skill"><b>rossark-motion-skill</b></a><br>Drawn characters that breathe, blink, look and act.<br><sub>by <a href="https://github.com/rossark0/rossark-motion-skill">rossark0</a></sub></td>
<td width="25%" valign="top"><a href=".claude/skills/manimce-best-practices"><img src="docs/previews/manimce-best-practices.webp" width="190" alt="manimce-best-practices example"></a><br><a href=".claude/skills/manimce-best-practices"><b>manimce-best-practices</b></a><br>The Manim code for it: equations, graphs, 3D.<br><sub>by <a href="https://github.com/adithya-s-k/manim_skill">Adithya S K</a></sub></td>
</tr>
</table>

| Skill | What it does |
|---|---|
| [`manim-composer`](.claude/skills/manim-composer) | A scene-by-scene plan for a maths or science explainer. By [Adithya S K](https://github.com/adithya-s-k/manim_skill). |
| [`animate`](.claude/skills/animate) | A short film with its own score, in seven styles or one matched to your references. By [cth9191](https://github.com/cth9191/animate). |
| [`pixelfx`](.claude/skills/pixelfx) | 244 pixel-art effects, and a way to make new ones. By [Patch](https://github.com/patch-gg/pixelfx). |

### From a video you already have

Cut a long video into clips, or rebuild an animation in code.

<table>
<tr>
<td width="25%" valign="top"><a href=".claude/skills/clipify"><img src="docs/previews/clipify.webp" width="190" alt="clipify example"></a><br><a href=".claude/skills/clipify"><b>clipify</b></a><br>The best moments of a long video as captioned vertical clips.<br><sub>by <a href="https://github.com/louisedesadeleer/clipify">Louise de Sadeleer</a></sub></td>
</tr>
</table>

| Skill | What it does |
|---|---|
| [`reanimate`](.claude/skills/reanimate) | An animation you like rebuilt in your code, then compared with the original frame by frame. By [Niaz Morshed](https://github.com/NiazMorshed2007/reanimate). |

### Find, write and check

The skills socials itself uses, before and after the edit.

| Skill | What it does |
|---|---|
| [`account-warmup`](.claude/skills/account-warmup) | New account? A day-by-day plan you do by hand on your phone, and a check that says when to start posting. *Full repo.* |
| [`agent-mode`](.claude/skills/agent-mode) | Runs the research with your coding agent as the model. *Full repo.* |
| [`write-script`](.claude/skills/write-script) | Turns an idea you picked into a script in your voice. *Full repo.* |
| [`hook-study`](.claude/skills/hook-study) | Studies how an account grabs attention in the first 3 seconds. *Full repo.* |
| [`why-stuck`](.claude/skills/why-stuck) | Compares your reels with the top ones and names the 3 biggest gaps. *Full repo.* |
| [`reel-check`](.claude/skills/reel-check) | Finds faults in a finished video before you post it, and shows how it differs from your best and weakest reels. *Full repo.* |
<!-- skills:end -->

## Use it for your account

0. **Install** with speech, so learning can hear the reels: `uv sync --extra whisper`. New account? Ask for `account-warmup` first.
1. **Keys.** In `.env` set `APIFY_TOKEN` (a free Apify account gives $5 of credit a month). That is the only key agent
   mode needs. To use an API instead, also set `LLM_PROVIDER` (`gemini`, `anthropic`, `openai`, or `claude-code` with
   no key) and `LLM_API_KEY`, and check it: `uv run socials ai check`.
2. **Profile.** Copy `profiles/example.yaml`, describe your niche, audience and voice, and list 10 to 50 accounts
   to learn from. `uv run socials profile check profiles/my-niche.yaml` names anything too vague; already posting?
   `uv run socials instagram my-niche analyze` reads your own reels first. Load it:
   `uv run socials profile apply profiles/my-niche.yaml`. No accounts yet? Leave `targets:`
   empty and search: `uv run socials utils my-niche targets find "what your niche posts"`, then `targets add` the
   ones you like.
3. **Run the loop.**

   ```bash
   uv run socials utils my-niche refresh --dry-run    # who would be fetched and what it costs
   uv run socials utils my-niche refresh              # fetch new posts (Apify)
   uv run socials utils my-niche learning             # why each strong post worked (LLM)
   uv run socials instagram my-niche ideas            # rank ideas up to your stock
   uv run socials instagram my-niche review           # mark ideas: review useful <id> / review skip <id>
   uv run socials instagram my-niche script <idea-id> # a script for one idea
   ```

## Agent mode (no model key)

Open your coding agent in this folder and ask it to "run the pipeline for my-niche". It runs:

```bash
uv run socials agent pipeline my-niche        # refresh -> learning -> ideas, in the background
uv run socials agent next                     # the next task: a prompt, and the frames of a reel to look at
uv run socials agent submit <task-id> answer.json
```

and loops `next` / `submit` until the run prints DONE. The pipeline does everything else (fetching, frames, transcripts,
checks, saving) and runs its usual checks on each answer. Claude Code reads `.claude/skills/agent-mode/SKILL.md`; Codex
and others read `AGENTS.md`. Scripts: `uv run socials agent run instagram my-niche script <idea-id>`.

It needs someone to start the agent, so for an unattended nightly job use an API provider (or `claude-code`).

`scripts/overnight.sh run` does refresh, learn and ideas for every profile in `NIGHTLY_PROFILES`; put it in cron.

## Before you write: what is everyone else saying?

`uv run socials utils my-niche voices --topic "..." --query "..."` listens to the top reels on a topic and tells you what
everyone says, where they disagree, and what nobody says. The `write-script` skill then refuses a script that has no opinion
of its own or repeats six words in a row from one of those reels. `hook-study` does the same for pictures: what an account's
hits show in the first 3 seconds that its flops don't. Both say the Apify cost first.

## Views stuck?

Ask Claude Code "why are my reels stuck?". The `why-stuck` skill compares your best and weakest recent reels with the top
reels on the same topics (first 3 seconds, opening line, layout, cuts, length, pace) and names the 3 biggest gaps, each with
a real reel as the example, plus what is not the problem. It says the Apify cost first (about $0.30-0.45). Your own Insights
numbers make it much sharper; without them it never guesses who swiped away.

Before you post a new video, ask "check this reel before I post it". The `reel-check` skill looks for faults in the file (black
first frame, silence, sound level, wrong shape) and shows how it differs from your best and weakest reels. On a first reel it checks the file only. It does not predict views.

## What it costs

| | Typical |
|---|---|
| Apify refresh, 100 accounts | about $0.25 (a free account covers about 20 refreshes a month) |
| Learning, one reel, Gemini 2.5 Flash | well under $0.01 (20 frames + transcript) |
| Ideas and script | a few cents a day |
| Agent mode | nothing extra: it uses your agent plan. A day of 10 reels, one idea run and two scripts is about 300k tokens in and 40k out |

Spending stops on its own when Apify credit drops under `APIFY_MIN_CREDIT_USD`.

You see what you spend. `refresh --dry-run` and `learning` say the expected Apify $ and tokens before they start;
every command ends with what it actually spent (Apify $ as Apify reports it, model calls, tokens in and out, and $,
or "on your Claude plan" for claude-code and agent mode); `uv run socials costs --days 7` totals the ledger in
`data/costs/`.

## Choosing a model

| `LLM_PROVIDER` | Default model | Notes |
|---|---|---|
| `agent` | your agent's model | no key: set by `socials agent run`/`pipeline`; see Agent mode |
| `gemini` | `gemini-3.5-flash` (learning: `gemini-3.5-flash-lite`) | cheapest for learning; `AI_NATIVE_VIDEO=1` sends the video file itself |
| `anthropic` | `claude-sonnet-5-5` | |
| `openai` | none, set `LLM_MODEL` | any OpenAI-compatible server via `LLM_BASE_URL`; `LLM_VISION=0` for text-only models |
| `claude-code` | `sonnet` | no key: runs the `claude` CLI headless on your Claude Code login; uses your plan's usage |

Several keys for one service: run a key gateway and set `LLM_BASE_URL` / `APIFY_BASE_URL` (`docs/providers.md`).

Learning watches the most media, so it can use its own model: `LEARN_PROVIDER`, `LEARN_MODEL`, `LEARN_API_KEY`.
Transcripts come from faster-whisper (`uv sync --extra whisper`, included in the Docker image). Details: `docs/providers.md`.

## More

| | |
|---|---|
| Every command and option | `docs/commands.md` |
| How each stage decides | `docs/how-it-works.md` |
| Which accounts get fetched | `docs/targets.md` |
| Tables | `docs/database.md` |
| Insights, posting and comment DMs | `docs/publishing.md` |
| Rules for contributors | `CONTRIBUTING.md`, `docs/design-rules.md` |

Also included: an audit of your own posts (`instagram <p> analyze`), a reel performance log
(`utils <p> tracking`), a score for each idea against your own best reels (`instagram <p> winners`), and the video skills above.

Optional, with your own Instagram token: Insights pulled into the log, posting finished reels, and comment-keyword DMs. Nothing
is posted without `--yes`. See `docs/publishing.md`.

## Limits

- Instagram only. Posts come from Apify's public scrapers; there is no browser automation, and no login unless
  you add your own Instagram token.
- Public numbers only: plays, likes and comments. Other people's shares, saves and retention are not public, so "worked" means likes
  or views well above the account's usual.
- Ideas are as good as the accounts you list.

## License

Apache 2.0, see `LICENSE` and `NOTICE`. If you use, fork or build on socials, keep the `NOTICE` file and credit
ArjunMal1311 (link back to this repo) in your own notices, docs or credits.

The bundled `.claude/skills/directing-stickman-videos` keeps its own MIT licence (`LICENSE` in that folder), and each
music and sound file in its audio library keeps its own licence and credit. `graph`, `stick-figure`, `minimal-graphics`,
`breakdown` and `map-route` keep their own MIT licence too (`LICENSE` in each folder). So do the skills listed above
with a link to their author; `NOTICE` says what was changed in each. Fonts in the video skills are under the SIL
Open Font License (the `OFL-*.txt` next to each font). `NOTICE` lists the other third-party material.
