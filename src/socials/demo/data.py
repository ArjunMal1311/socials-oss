"""Made-up data for `socials demo`: a home-cooking niche, three invented accounts and their posts, and what a
model would answer about each strong post. Nothing here is a real account or a real post."""

PROFILE_YAML = """\
slug: demo
creator_context:
  instagram_handle: demo_kitchen
  identity:
    niche: home cooking for busy people
    content_goal: grow an audience that cooks along on weeknights
  offer:
    what_they_make: 15-minute weeknight recipes filmed in a small apartment kitchen
    unique_mechanism: every recipe is cooked and timed on camera, no cuts that hide steps
  audience:
    who: people who work full time and want home-cooked dinners without planning
    pains:
      - no time after work
      - recipes that need ingredients nobody has
  voice:
    tone: friendly, direct, a bit funny
    language: English
  content_strategy:
    core_topics: [one-pan dinners, meal prep, pantry swaps]
settings:
  reels_per_day: 1
  stock_days: 3
  min_reach_multiple: 2.0
targets: [demo_quickpan, demo_mealprep_lab, demo_pantry_hacks]
"""

ACCOUNTS = {
    "demo_quickpan": {"followers": 48000, "usual_views": 12000},
    "demo_mealprep_lab": {"followers": 91000, "usual_views": 20000},
    "demo_pantry_hacks": {"followers": 23000, "usual_views": 6000},
}

# The posts that beat their account's usual views. Each carries what the demo model says about it.
STRONG_POSTS = [
    {
        "account": "demo_quickpan", "views": 64000,
        "caption": "One pan, no chopping board: the lazy garlic butter pasta that cooks in the sauce",
        "lesson": "Shows the finished dish in the first second, then proves the 'one pan' claim by never cutting away from the pan.",
        "hook_visual": "Close-up of glossy pasta lifted out of a single pan, steam rising",
        "hook_spoken": "This whole dinner is one pan and zero chopping.",
        "idea": {
            "coreTopic": "Pasta cooked directly in its sauce, one pan, no draining",
            "hookDraft": "Stop boiling pasta water: this cooks in the sauce",
            "reframed": "The pasta water step is optional; cooking pasta in the sauce saves a pot and makes it creamier.",
            "description": "Film the full cook in one shot from above, start with the finished plate, then rewind to the empty pan.",
            "recipient": "the flatmate who leaves the pasta pot soaking for days",
            "sendLine": "this is literally one pan, no more pot in the sink",
            "portableFact": "pasta can cook in its own sauce with no separate water",
        },
    },
    {
        "account": "demo_quickpan", "views": 51000,
        "caption": "Sheet pan fajitas while you shower. Oven does everything.",
        "lesson": "Sells time, not taste: the on-screen clock shows how little hands-on work the recipe needs.",
        "hook_visual": "Phone timer on the counter next to a raw sheet pan of peppers",
        "hook_spoken": "Put this in the oven and go take a shower.",
        "idea": {
            "coreTopic": "Hands-off sheet pan dinner timed against a shower",
            "hookDraft": "Dinner that cooks itself while you shower",
            "reframed": "The real cost of cooking is hands-on time, so show the timer instead of the chopping.",
            "description": "Split screen: oven on one side, a timer on the other; cut back only when it is done.",
            "recipient": "the coworker who says there is no time to cook after work",
            "sendLine": "you literally shower while this cooks, no excuses now",
            "portableFact": "a sheet pan dinner needs only the prep before the oven",
        },
    },
    {
        "account": "demo_mealprep_lab", "views": 98000,
        "caption": "Sunday prep that does not taste like Sunday prep by Thursday",
        "lesson": "Names the exact failure the audience has (sad Thursday leftovers) before showing the fix: sauces stored apart.",
        "hook_visual": "A soggy container labelled THURSDAY next to a fresh-looking one",
        "hook_spoken": "Your Thursday lunch is sad because of one mistake.",
        "idea": {
            "coreTopic": "Store sauces apart so prepped meals stay fresh all week",
            "hookDraft": "Why prepped lunches go soggy by Thursday",
            "reframed": "Meal prep fails at mid-week because sauce sits on the food; keeping it apart fixes the texture.",
            "description": "Same meal two ways, opened side by side on Thursday, one with sauce stored apart.",
            "recipient": "the friend who gave up on meal prep after one week",
            "sendLine": "this is why your prep went soggy, keep the sauce apart",
            "portableFact": "keeping sauce in a separate pot stops prepped food going soggy",
        },
    },
    {
        "account": "demo_mealprep_lab", "views": 74000,
        "caption": "Three dinners from one tray of roasted vegetables",
        "lesson": "One base, three outcomes: the payoff is variety, shown as three plates in the final frame.",
        "hook_visual": "Three different plates in a row, then a hard cut to one tray of vegetables",
        "hook_spoken": "These three dinners all came from one tray.",
        "idea": {
            "coreTopic": "Turn one tray of roasted vegetables into three different dinners",
            "hookDraft": "Three dinners, one tray of vegetables",
            "reframed": "Batch cooking gets boring because people repeat the meal; repeat the base instead.",
            "description": "Open on the three plates, then show the single tray and each turn: tacos, soup, grain bowl.",
            "recipient": "the partner who complains about eating the same leftovers",
            "sendLine": "same veg, three totally different dinners, we should do this",
            "portableFact": "one roasted vegetable base can become tacos, soup and a bowl",
        },
    },
    {
        "account": "demo_pantry_hacks", "views": 33000,
        "caption": "No buttermilk? Milk and lemon, five minutes. Pancakes saved.",
        "lesson": "A swap the viewer can use tonight with what is already in the fridge; the before/after batter makes it believable.",
        "hook_visual": "Milk curdling slightly in a glass as lemon is squeezed in",
        "hook_spoken": "You do not need to buy buttermilk.",
        "idea": {
            "coreTopic": "Make a buttermilk swap from milk and lemon juice",
            "hookDraft": "Never buy buttermilk again",
            "reframed": "Recipes that call for buttermilk are not off-limits; milk with lemon juice behaves the same.",
            "description": "Side by side pancakes from real buttermilk and the swap, flipped at the same moment.",
            "recipient": "the sister who skips recipes when one ingredient is missing",
            "sendLine": "you can make buttermilk from milk and lemon, try it",
            "portableFact": "milk with lemon juice works as a buttermilk swap",
        },
    },
    {
        "account": "demo_pantry_hacks", "views": 29000,
        "caption": "Frozen spinach is better than fresh for this one",
        "lesson": "A contrarian claim (frozen beats fresh) is proved on screen with a side by side, which drives comments.",
        "hook_visual": "Fresh spinach wilting into nothing next to a frozen block holding its volume",
        "hook_spoken": "For this recipe, frozen spinach wins.",
        "idea": {
            "coreTopic": "Frozen spinach beats fresh in cooked dishes",
            "hookDraft": "Frozen spinach is the better choice here",
            "reframed": "Fresh spinach shrinks to almost nothing when cooked; frozen gives the same amount for less money.",
            "description": "Cook a big bag of fresh and a small frozen block side by side and compare the pans.",
            "recipient": "the roommate who throws out slimy spinach every week",
            "sendLine": "stop buying fresh spinach for cooking, frozen is better",
            "portableFact": "a big bag of fresh spinach cooks down to a spoonful",
        },
    },
]


def post_for_caption(text: str):
    """The strong post whose caption appears in this text, or None."""
    for post in STRONG_POSTS:
        if post["caption"] in (text or ""):
            return post
    return None
