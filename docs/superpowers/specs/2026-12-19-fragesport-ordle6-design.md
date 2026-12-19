# Dagens frågesport and Ordle (6 letters): design

2026-12-19. Two new daily games for hjarngympa.se, built in this order.

## Why

AdSense is approved but revenue is low because traffic is low (~12 Google
search visits a day). Dagens ord brings half of all clicks because people come
back every day. Two more daily games give returning players more reasons to
come back, and each targets search demand the site does not reach today:

- **Ordle**: "ordle" ~301 000/mo (DataForSEO, Aug 2026), difficulty 18. No
  Swedish game owns the name; searchers mean any Swedish Wordle clone. The site
  gets zero impressions for it today.
- **Frågesport**: "frågesport" 6 600/mo, difficulty 0. No Swedish site showed a
  real "dagens frågesport" in a SERP check.

Success: both pages indexed and getting impressions for their terms within
~6 weeks; returning daily players on both (streak numbers in localStorage are
the only per-player signal; there is no backend).

## Non-goals and anti-goals

- No backend, no accounts, no leaderboards (CLAUDE.md: the streak is the only
  leaderboard).
- No archive of past quizzes in v1: it would publish every answer.
- Dagens ord's title, H1 and copy stay untouched: "ordlek" at pos ~5.7 carries
  the site. Ordle must not cannibalise it.
- Anti-goal: a quiz answer that is wrong. A wrong fact costs more trust than
  the game earns.

## Approaches considered

**Ordle.** One sensible way: reuse Dagens ord with the letter count as a page
setting. A separate game core was rejected (duplicates `wordgame-core.js`,
which already handles any length); retitling Dagens ord for "ordle" was
rejected (risks the "ordlek" ranking).

**Quiz format.** Offered: (1) tipspromenad, 12 questions answered 1/X/2 plus a
tie-break, ~720 questions per 60 days; (2) 5 questions with 4 choices each,
~900 questions per 6 months. **Jonas picked (2)**, the 5-question quiz.

**Question authoring.** Jonas decided Claude writes the bank, with a separate
fact-check pass against sources and no manual review by him.

## Design: Ordle (6 letters)

- Route `/ordle/`. Title aims at "ordle" (e.g. "Ordle – dagens ord med sex
  bokstäver, gratis | hjärngympa"); H1 "Ordle"; own how-to, strategy text and
  FAQ in the same depth as other game pages (600+ words, AdSense content bar).
- `dagens-ord.js` reads the letter count from the page (`data-cols="6"`,
  default 5) instead of the constant `COLS = 5`. Rows stay 6. Answer list and
  validation list come from `words{N}.txt` / `words{N}all.txt`.
- `tools/build-wordlist.py` gets a mode that emits only `words6.txt` (curated
  answers, same selection rules as `words5.txt`) and `words6all.txt` (all valid
  6-letter forms). **`words5*.txt`, `words9.txt` and `words.txt` must stay
  byte-identical**: re-running the full script against newer Språkbanken data
  would change every Dagens ord answer from today on. Same sources, same CC BY
  attribution.
- Separate localStorage key and stats per length, so a 5-letter streak and a
  6-letter streak do not overwrite each other. The answer for a day is chosen
  from `words6.txt`, which is written in a fixed seeded-shuffled order, so the
  answer is not simply the Nth most common word. Dagens ord's 5-letter pick
  does not change, in JS or in `build.py`.
- Ordle gets a "past answers" list like Dagens ord: `build.py`'s pick is
  generalised to take the list, permutation and epoch, with a test that the
  Python and JS picks agree for 6 letters too.
- Share text: "Ordle #N 4/6" plus the emoji grid.
- Linked from home, /spel/ and Dagens ord's "more games" area; Dagens ord links
  to Ordle and back.

## Design: Dagens frågesport

**Play.** Five multiple-choice questions, four options each, one at a time.
After each answer: right/wrong, the correct option highlighted, and a one- or
two-sentence "Visste du?" explanation. End panel: score 0–5, a row of five
🟩/🟥, share button, site streak bump (`streak-core.js`, any finished quiz
counts), "Nytt quiz i morgon" note. Refreshing mid-quiz keeps progress
(localStorage keyed by date, like Dagens ord).

**Same quiz for everyone, changing at Swedish midnight** (`Europe/Stockholm`,
as Dagens korsord does).

**Schedule = file order.** `site/data/fragesport.json` is an append-only array.
Day N (days since a fixed epoch, launch day = 0) uses questions
`[5N .. 5N+4]`. The author shuffles categories when appending a batch, so the
file order *is* the schedule; adding questions extends the run without
reshuffling anything already played. If N runs past the bank, wrap modulo the
number of full days.

**Question record:**

```json
{ "q": "Vilken är Sveriges största sjö?",
  "options": ["Vänern", "Vättern", "Mälaren", "Hjälmaren"],
  "answer": 0,
  "why": "Vänern är 5 650 km² och därmed Sveriges och EU:s största sjö.",
  "source": "https://sv.wikipedia.org/wiki/Vänern",
  "cat": "geografi" }
```

Options are displayed in a per-day shuffled order (seeded by date, so the same
for everyone), so the correct answer is not always first.

**Content.** Swedish, general knowledge, aimed at adults who like
korsord/patiens (the site's audience; older skew). Categories roughly even:
geografi, historia, natur, språk, kultur (musik/film/litteratur), vetenskap,
sport, mat, Sverige. Mix of easy and medium per day; no trick questions, no
facts that change yearly (populations "ungefär", record holders, current
office-holders are avoided), no politics or religion as opinion.

**Launch bank: 365 questions (73 days).** Then batches of ~150 to reach ~900.

**Order.** Ordle ships first as its own PR. The quiz ships when the full
launch bank has passed fact-check.

**Fact-check.** Every question carries a `source` URL a reader can check. A
second pass, separate from the author, fetches each source page and verifies each answer and the
explanation against the source and rejects anything ambiguous (two defensible
options, outdated figures). Tests enforce the mechanical rules; CI does not fetch the URLs (network
flakiness would block deploys).

**Tests (node:test, in `tools/test.js`):**
- every record has q, 4 distinct options, answer 0–3, why, source (https), cat
- no duplicate questions; no question text contains its own answer
- options shuffle is deterministic per date and keeps the answer mapping
- the Stockholm-date day index; day N picks `[5N..5N+4]`
- no test on bank size: a failing CI check would block every deploy, including
  the daily Dagens ord rebuild. The quiz wraps when the bank runs out; the
  run-out date is recorded in the project memory so a batch gets written
  before it

**Page.** Route `/fragesport/`, title aiming at "frågesport" (e.g. "Dagens
frågesport – fem frågor om dagen, gratis | hjärngympa"), H1 "Dagens
frågesport", how-to, FAQ, 600+ words of real content. Ads follow the existing
pattern (mobile top banner, one slot in the result panel, desktop sidebar),
never between questions. The legacy `/start/`-style redirect stubs stay as
they are.

**Code layout (repo rule: rules in a tested core):**
`fragesport-core.js` (day index, picking, option shuffle, scoring, share text;
UMD, no DOM) + `fragesport.js` (rendering, input, storage).

## Calls made by Claude (correct if wrong)

- The shared result-panel extraction CLAUDE.md calls "due" is **not** part of
  this work; both games use the existing per-game wiring. It stays its own
  refactor PR.
- No bank-size test (see Tests). No archive of past quizzes.

## Left to the builder

- Exact copy, titles within the site's length limits, FAQ wording.
- Which "more games" lists to add the two pages to, following existing pages.
- Epoch dates for both games.
