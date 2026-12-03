# Hold the Line judge Q&A

Practice the three main answers out loud. Start with the short answer. Use the details below it if a judge asks you to go deeper. Ryan can pull up the relevant view while the speaker answers.

## Three answers to practice

### What does “28.6 lower” mean? (Slide 2)

> When Isaac Okoro sat, Chicago’s scoring margin was 28.6 points lower per 100 estimated possessions with Patrick Williams on the floor than with both Okoro and Williams on the bench. That’s how the team played across 48 matched games.

**If they ask whether Williams caused the gap.** It’s a team number. Scoring margin is points scored minus points allowed, and who else played and when the coach used each lineup can affect it. We use the gap to decide which film to review first.

**If they ask whether one game drove it.** Dropping each game one at a time gave the same direction. When we removed minutes with either team ahead by more than 20 points, the gap was smaller and the 95% interval included zero. The full sample’s interval was **−50.4 to −9.4** points per 100 estimated possessions.

### Does that mean you’d play Collins instead of Williams? (Slide 4)

> We show the most played five from each group. They share four players, so Williams and Zach Collins stand out when you put the lineups side by side. They’re lineup examples. The film timestamps give examples from both groups, whose exact fives can vary. The scoring gap comes from all matched lineups.

**If they ask for a head-to-head comparison.** Those two fives alone had too little comparable playing time to make a call. The overall comparison still favored the group without Williams after we dropped the pictured Collins lineup.

### Why does High stakes say “Keep both options open”? (Slide 5)

> High stakes looks at regulation minutes when a few points could swing the estimated chance of winning. Across 30 matched games, the estimate leans toward the minutes when both Okoro and Williams were on the bench. The interval includes zero, so either option could have the better scoring margin. I’d keep both options open.

**If they point to “8.7 lower.”** That estimate leans toward the group without Williams. The 95% interval from **−85.1 to +39.8** still includes zero, so the data leave the better option unclear. Both numbers appear in the **High stakes → Comparison summary**.

## Likely follow-up questions

**How did you make the comparison fair?** We start with games where Chicago played both options while Okoro sat. We compare minutes with similar scores, time left, and mixes of starters and reserves. The individual players can vary.

**What decision does the dashboard support?** It helps coaches decide which rotation to investigate when a starter rests. Compare scoring margin and turnovers in similar game situations, then use the lineup examples and film cues to check what happened. For Chicago, start with clips where both Okoro and Williams were on the bench.

**What should a coach watch first?** Open **All minutes → Comparison details → What to watch**. Chicago committed **17.1 turnovers per 100 estimated possessions with Williams on** and **12.9 with both Okoro and Williams on the bench**, while Okoro sat. Start a few seconds before **10:05** and **6:34** in Q2 at Portland on Nov. 19, 2025. The table also gives **8:24** and **10:07** in Q4 against New Orleans on Dec. 14. Compare the ball handler’s options. These are selected team possessions from the organizer’s play-by-play.

**Can we compare turnovers for other players?** Yes. Open **Comparison details** and find the **Turnovers** row. When there is enough comparable data, it shows team turnovers per 100 estimated possessions with and without the selected reserve. It uses the same comparable situations and weights as the scoring comparison. This is a team rate, so it does not tell us who caused the turnovers.

**What do −26.2 before matching and −28.6 after matching mean?** Open **All minutes → Comparison details → Before and after matching**. Both numbers subtract Chicago’s scoring margin with both Okoro and Williams on the bench from its margin with Williams on and Okoro off, per 100 estimated possessions. Before matching uses all eligible minutes under the selected filters in games where both options played. After matching uses comparable situations and weights both options to the same mix of situations. Both estimates point toward reviewing the lineups with both Okoro and Williams on the bench first. The difference reflects which minutes count and how they are weighted.

**Why estimated possessions?** We estimate pace for each period and apply it to the time each lineup played. That puts the scoring margins on the same scale, even when a group played in faster periods. Short stretches can differ from the period’s average pace.

**What’s the difference between Close game and High stakes?** Close game keeps minutes within five points. High stakes uses the score and regulation clock to find moments when a small scoring swing would move the win estimate. The same score gap can matter more or less depending on the clock.

**How did you check the win estimate?** We trained and calibrated the win model on organizer data from 2024–25 and checked it on 1,162 games from 2025–26. It helps choose the High stakes moments. The lineup comparison still measures scoring margin.

**What does “Insufficient comparable data to estimate” mean?** The selected filters leave too little comparable time or too few games. Use **Broaden comparison** when available to clear the extra filters and keep the same players. “Keep both options open” means we had enough time to estimate the gap and the range still leaves either direction possible.

**Why do so many filter combinations have too little data?** Filters like one quarter or the same five opponents cut down the minutes we can fairly compare with and without the reserve. We keep the same minimums for matched minutes, games, and coverage on both sides because a few short stretches can give a misleading picture.

**What data and tools did you use?** We used the organizer’s play-by-play. The lineup results come from games labeled Regular Season in 2025–26. AI helped with analysis, coding, and drafting. The figures come from the data and can be reproduced. [AI disclosure](../docs/AI_DISCLOSURE.md)

[Live demo script](https://github.com/ryanyu808/hold-the-line/blob/main/docs/LIVE_DEMO.md) · [Speaking script](SPEAKING_SCRIPT.md) · [Method and Chicago checks](../docs/RESERVE_EVALUATION.md)
