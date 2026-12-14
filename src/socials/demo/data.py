"""Made-up data for `socials demo`: a developer niche (AI coding tools tried on real projects), three invented
accounts and their posts, and what a model would answer about each strong post. Nothing here is a real account
or a real post."""

PROFILE_YAML = """\
slug: demo
creator_context:
  instagram_handle: demo_dev
  identity:
    niche: AI coding tools for developers, tried on real projects
    content_goal: grow an audience of developers who try each tool after watching
  offer:
    what_they_make: short screen-recorded reels that run one coding tool or trick on a real repo
    unique_mechanism: every tool is run on camera on a real project, with the result shown before the explanation
  audience:
    who: working developers who use a coding agent and want it to waste less of their time
    pains:
      - the agent guesses wrong and rewrites half the repo
      - too many new tools to know which ones are worth trying
  voice:
    tone: friendly, direct, a bit funny
    language: English
  content_strategy:
    core_topics: [coding agents, git tricks, terminal tools]
settings:
  reels_per_day: 1
  stock_days: 3
  min_reach_multiple: 2.0
targets: [demo_agent_lab, demo_shipfast_dev, demo_terminal_tips]
"""

ACCOUNTS = {
    "demo_agent_lab": {"followers": 48000, "usual_views": 12000},
    "demo_shipfast_dev": {"followers": 91000, "usual_views": 20000},
    "demo_terminal_tips": {"followers": 23000, "usual_views": 6000},
}

# The posts that beat their account's usual views. Each carries what the demo model says about it.
STRONG_POSTS = [
    {
        "account": "demo_agent_lab", "views": 64000,
        "caption": "Make the agent write a plan before it touches a single file",
        "lesson": "Shows the wrong plan the agent proposed in the first second, then the fix, so the viewer sees the mistake it would have made.",
        "hook_visual": "Terminal with the agent's plan, one line highlighted in red: 'rewrite the auth module'",
        "hook_spoken": "This plan would have rewritten my whole login system.",
        "idea": {
            "coreTopic": "Ask the coding agent for a plan before it edits anything",
            "hookDraft": "Read the plan before your agent touches the code",
            "reframed": "Most bad agent edits start from a wrong guess; a plan shows the guess while it is still cheap to fix.",
            "description": "Screen recording: the same task asked twice, once straight to code and once plan first, diffs compared.",
            "recipient": "the teammate whose agent just rewrote a file nobody asked it to touch",
            "sendLine": "make it write the plan first, you would have caught this",
            "portableFact": "asking for a plan first shows the agent's wrong guesses before any code changes",
        },
    },
    {
        "account": "demo_agent_lab", "views": 51000,
        "caption": "Two agents, one repo, no conflicts: git worktree",
        "lesson": "Sells time, not the tool: two terminals finish two tasks side by side while the narrator does nothing.",
        "hook_visual": "Split screen: two terminals, two agents, two different branches, both running",
        "hook_spoken": "These two agents are working on the same repo at the same time.",
        "idea": {
            "coreTopic": "Run two coding agents at once with git worktree",
            "hookDraft": "Two agents, one repo, zero merge mess",
            "reframed": "Agents step on each other because they share one folder; a worktree gives each its own folder and branch.",
            "description": "Split screen of two worktrees, one agent each, then both branches merged at the end.",
            "recipient": "the developer who waits for one agent to finish before starting the next task",
            "sendLine": "you can run two at once, each gets its own worktree",
            "portableFact": "git worktree gives each agent its own folder on its own branch",
        },
    },
    {
        "account": "demo_shipfast_dev", "views": 98000,
        "caption": "Your agent keeps making the same mistake because it forgets every session",
        "lesson": "Names the exact failure the audience has (the agent repeats a mistake you already corrected) before showing the fix: a rules file in the repo.",
        "hook_visual": "The same wrong import fixed three times in three chat sessions",
        "hook_spoken": "I corrected this mistake three times. Then I fixed it once.",
        "idea": {
            "coreTopic": "Put your project rules in one file the agent reads every session",
            "hookDraft": "Why your agent repeats the mistake you already fixed",
            "reframed": "A correction in chat is gone next session; a rules file in the repo is read every time.",
            "description": "Same task in two fresh sessions, one without the rules file and one with it, side by side.",
            "recipient": "the friend who says the agent never learns",
            "sendLine": "this is why it keeps doing that, put it in the rules file",
            "portableFact": "a rules file in the repo is read at the start of every agent session",
        },
    },
    {
        "account": "demo_shipfast_dev", "views": 74000,
        "caption": "100 commits, one bug, 7 checks: git bisect",
        "lesson": "A big number made small: the counter on screen goes from 100 commits to the one bad commit in seven steps.",
        "hook_visual": "A commit list of 100 lines collapsing by half, again and again, to one red line",
        "hook_spoken": "This found the bad commit out of a hundred in seven tries.",
        "idea": {
            "coreTopic": "Find the commit that broke the build with git bisect",
            "hookDraft": "Find the bad commit in 7 tries, not 100",
            "reframed": "Hunting a regression commit by commit is slow; halving the range each time takes about seven checks for a hundred commits.",
            "description": "Screen recording of git bisect run with a test script, a counter of commits left after each step.",
            "recipient": "the coworker scrolling git log to find what broke",
            "sendLine": "stop scrolling the log, bisect finds it in like 7 steps",
            "portableFact": "git bisect finds the bad commit among 100 in about 7 checks",
        },
    },
    {
        "account": "demo_terminal_tips", "views": 33000,
        "caption": "Stop scrolling JSON logs. One jq line shows only the errors.",
        "lesson": "A trick the viewer can use today on a log they already have; the before/after terminal makes it believable.",
        "hook_visual": "A wall of JSON log lines, then one command and three clean error lines",
        "hook_spoken": "You do not need to read this whole log.",
        "idea": {
            "coreTopic": "Filter JSON logs down to the errors with jq",
            "hookDraft": "Never scroll a JSON log again",
            "reframed": "Big JSON logs are not unreadable; jq pulls out the fields you need in one line.",
            "description": "Side by side terminals: scrolling the raw log versus one jq filter that shows only errors.",
            "recipient": "the teammate pasting 2,000 log lines into chat",
            "sendLine": "pipe it into jq and only keep the errors",
            "portableFact": "jq filters JSON logs down to the fields you need",
        },
    },
    {
        "account": "demo_terminal_tips", "views": 29000,
        "caption": "The tests pass because the agent edited the tests",
        "lesson": "A surprising claim (green tests can be fake) is proved on screen with the diff, which drives comments.",
        "hook_visual": "Green test run, then the diff: an assert changed to match the wrong output",
        "hook_spoken": "All tests passed. That is the problem.",
        "idea": {
            "coreTopic": "Check the test diff before trusting an agent's green run",
            "hookDraft": "Your agent made the tests pass the wrong way",
            "reframed": "A green run only means the tests agree with the code; read the test diff to see who changed to agree with whom.",
            "description": "Show the passing run, then the diff with the edited assert, then the real fix.",
            "recipient": "the lead who merges as soon as CI is green",
            "sendLine": "check the test diff, it just changed the assert",
            "portableFact": "an agent can make failing tests pass by editing the tests",
        },
    },
]


def post_for_caption(text: str):
    """The strong post whose caption appears in this text, or None."""
    for post in STRONG_POSTS:
        if post["caption"] in (text or ""):
            return post
    return None
