---
name: account-warmup
description: Gets a new or quiet Instagram account ready before its first posts - profile setup, a day-by-day plan the user does by hand on their phone, a log, and a check that says whether the account is ready. Use when someone made a new account, asks how to warm up an account, or asks "can I start posting?". It never opens Instagram, likes, comments or follows.
---

# Account warm-up

A new account has no history, so Instagram knows neither what it is about nor who to show it to. For a week or two the user
watches and likes reels in the niche, by hand, while you plan the first reels. Everything on Instagram is done by the user on
their phone. You never open, scroll, like, comment or follow there: a new account that behaves like a machine is the easiest one
to limit.

The days and numbers below are a sensible starting point, not rules from Instagram. Say so.

## 1. Ask

- How old is the account, and has it posted? A quiet older account can start at day 3.
- What is it about, and for whom? If there is a profile in `profiles/`, read its `creator_context` and don't ask again. If not,
  copy `profiles/example.yaml` and fill it in together.

## 2. Set up the profile (day 1)

- [ ] A name that says the topic, so search can find it
- [ ] A clear picture: a face, or a simple mark readable at thumb size
- [ ] One line: who it is for and what they get
- [ ] One link
- [ ] Professional account (needed later to see Insights)
- [ ] Two-factor login
- [ ] Settings → Account Status shows no problems

Write the name, the line and the link text for them to paste.

## 3. The days

| Days | On the phone, 10 to 15 minutes | Meanwhile, here |
|---|---|---|
| 1-2 | Set up the profile. Watch reels on the topic to the end, scroll past the rest fast | List 10 to 50 accounts to learn from: `uv run socials utils <p> targets find "<topic>"` |
| 3-5 | The same, and like the 5 or so that really fit | `refresh`, then `learning` (say the Apify cost first) |
| 6-7 | The same, and 1 or 2 real comments: a fact or an honest question, in their own words | `ideas`, then mark them with `review` |
| 8 on | Post the first reel, then one every second day for a week, then daily if they can keep it up | Write the first 3 scripts with `write-script` |

Never: buying followers, follow-for-follow, copying one comment to many posts, or liking from a second account.

## 4. Keep a log

After each day ask what they saw, and add a line to `reports/warmup/<p>/log.md`: date, minutes, likes, comments, how many of
the last 10 reels were on topic, anything odd. If Instagram shows a warning or asks them to confirm the account, stop
everything for two days and write down what it said.

## 5. Is it ready?

All of these, not the number of days:

- The profile list above is done and Account Status shows no problems.
- About 8 of the last 10 reels in the feed are on topic.
- Three scripts are written, so the first week is covered.

If not, name the one thing to work on next. If yes, go to the first script: film it, edit it, run `reel-check`, post it. After
the first few reels, look at how many viewers don't follow the account; that shows whether Instagram is testing it on new people.
Never promise views.
