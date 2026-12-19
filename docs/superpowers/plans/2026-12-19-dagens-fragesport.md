# Dagens frågesport Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native, as chosen for Ordle) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A daily five-question Swedish quiz at `/fragesport/`, the same for everyone, changing at Swedish midnight, with a fact-checked 365-question launch bank.

**Architecture:** `fragesport-core.js` (UMD, no DOM) does the day math, picks five questions by file order, shuffles each question's options with a date seed, and builds the share text. `fragesport.js` renders one question at a time, stores progress per Swedish date in localStorage, and bumps the site streak through `window.markPlayed`. Questions live in `site/data/fragesport.json`, an append-only array whose order is the schedule.

**Tech Stack:** Static HTML/CSS/vanilla JS, Python stdlib build (unchanged), `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-19-fragesport-ordle6-design.md` ("Design: Dagens frågesport").

## Global Constraints

- Epoch = the launch day = quiz #1. Tests use `2026-12-21`; the real value is set to the ship date in Task 4 Step 3 (one constant in `fragesport-core.js`, default argument of `dayNumber`). The date is the **Swedish** date (`Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Stockholm' })`), as Dagens korsord.
- Day N (0-based from epoch) uses bank entries `[5N .. 5N+4]`; past the end it wraps modulo `floor(bank.length / 5)` days. The bank is append-only; never reorder or edit a played question's answer.
- Record: `{ q, options[4], answer 0–3, why, source (https URL), cat }`, `cat` ∈ `geografi historia natur språk kultur vetenskap sport mat sverige`.
- No ad between questions or adjacent to the question card; ads only in the three existing placements (mobile top banner, result panel via `mountAd`, desktop sidebar). Auto Ads stay off.
- Product text ≥17px, body 19px, tap targets ≥48px; colour never the only signal (right/wrong carry ✓ / × marks).
- Swedish copy, English code/commits; page ≥600 words of real content; title ≤70, desc 70–160.
- No CI test fetches URLs; no bank-size test (would block deploys). Record the run-out date in project memory at ship.
- Content: Swedish general knowledge for adults (45+ skew), easy–medium, one unambiguous right answer, no yearly-changing figures, no current office-holders, no opinion on politics/religion.

## Review Focus

1. A player who answers two questions, closes the tab and returns the same day: resumes at question 3 with the first two answers kept; returning after Swedish midnight gets a fresh quiz.
2. A visitor outside Sweden near midnight (e.g. UTC-5 at 20:00): gets the same quiz as Sweden, not their local date's.
3. Double-tapping an option or tapping during the reveal: counts once, never skips a question.
4. A question whose correct option text is longer than the others, or an option with å/ä/ö: renders within 360px without overflow, tap target ≥48px.
5. Share text never reveals answers (only score and ✓/× row).

---

### Task 1: Quiz core

**Files:**
- Create: `site/assets/fragesport-core.js`
- Test: `tools/test.js` (new `// ---- frågesport` section)

**Interfaces:**
- Produces (global `FragesportCore` / module export):
  - `swedishDate(date: Date) -> 'YYYY-MM-DD'`
  - `dayNumber(dateStr, epochStr = '2026-12-21') -> int` (0 on epoch day; negative before)
  - `today(bank, dateStr, epochStr?) -> { no: int (1-based quiz number), questions: [{ q, options[4], answer, why, source, cat }] }` — options shuffled with a mulberry32 RNG seeded by FNV-1a of `dateStr + ':' + i`, `answer` remapped to the new position
  - `shareText(no, marks: boolean[5]) -> string` — `"hjärngympa — Dagens frågesport #<no>\n<score>/5 " + ✅/❌ row + "\n\nhttps://hjarngympa.se/fragesport/"`

- [ ] **Step 1: Write the failing tests:**
  - `frågesport: the date is Swedish` — `swedishDate(new Date('2026-12-21T23:30:00Z'))` → `'2026-12-22'`; `new Date('2026-12-21T22:59:00Z')` → `'2026-12-21'`.
  - `frågesport: day N takes questions 5N..5N+4 and wraps` — fake bank of 23 records with `q: 'Q' + i`; `today(bank, '2026-12-21').questions.map(x=>x.q)` = Q0..Q4, `no` = 1; `'2026-12-22'` → Q5..Q9; `'2026-12-25'` (day 4, only 4 full days) → Q0..Q4.
  - `frågesport: options are shuffled per date but the answer follows its text` — for 60 dates, every question's `options[answer]` equals the original correct option text and options are a permutation of the original; at least one date where the correct option is not at index 0; same date twice → identical result.
  - `frågesport: the share text carries score and marks, never an answer` — `shareText(3, [true,false,true,true,false])` contains `#3`, `3/5`, `✅❌✅✅❌`, and no text from any option.
- [ ] **Step 2: Run** `node --test tools/test.js` → the four new tests FAIL (module missing).
- [ ] **Step 3: Implement** `fragesport-core.js` with the signatures above. mulberry32 and FNV-1a are the same functions as `dagens-korsord-core.js:22-39`; copy them (`// ponytail: duplicated from dagens-korsord-core.js, extract a shared rng module if a third game needs it`).
- [ ] **Step 4: Run** → all PASS.
- [ ] **Step 5: Commit** `feat: add the dagens frågesport rules core`

### Task 2: Bank format checks + first batch (73 questions)

**Files:**
- Create: `site/data/fragesport.json`
- Test: `tools/test.js`

**Interfaces:**
- Produces: the bank file consumed by Task 3 (fetched at `/data/fragesport.json`) and by Task 1's `today()`.

- [ ] **Step 1: Write the failing tests:**
  - `frågesport bank: every record is complete` — each has non-empty `q` ending in `?`, 4 distinct non-empty options, integer `answer` 0–3, non-empty `why`, `source` matching `/^https:\/\//`, `cat` in the allowed set.
  - `frågesport bank: no duplicates and no give-aways` — no two equal `q` (case-insensitive); `q` does not contain `options[answer]` (case-insensitive, for answers ≥4 chars).
  - `frågesport bank: whole days and a category mix` — `length % 5 === 0`; no day has more than 2 questions of one `cat`.
- [ ] **Step 2: Write batch 1** (73 → round to 75 questions = 15 days) in Swedish: write each question from a source you open (Wikipedia sv/en, Nationalencyklopedin-free pages, SCB, SMHI, official sites); `why` states the fact with the figure or reason; mix categories within each day; 2 easy + 2 medium + 1 slightly harder per day.
- [ ] **Step 3: Fact-check batch 1 with a separate agent** (Agent tool, general-purpose, fresh context): it fetches every `source`, and for each record returns `ok` or `reject: <reason>` (answer not supported by source, two defensible options, figure likely to change, source dead). Replace every rejected record and re-check the replacements until all are `ok`. Keep its report in the ledger workspace.
- [ ] **Step 4: Run** `node --test tools/test.js` → bank tests PASS.
- [ ] **Step 5: Commit** `feat: add the first 75 fact-checked frågesport questions`

### Task 3: The quiz page

**Files:**
- Create: `site/assets/fragesport.js`, `site/pages/fragesport/index.html`
- Modify: `site/assets/games.css` (quiz card styles), `site/pages/index.html`, `site/pages/spel/index.html` (game cards), `tools/test.js` (JSON-LD block count +1)
- Test: `tools/test.js`

**Interfaces:**
- Consumes: `FragesportCore.today/swedishDate/shareText` (Task 1); `/data/fragesport.json` (Task 2); `window.markPlayed(panel)` and `window.mountAd(ins)` from `app.js`.
- Produces: localStorage key `fragesport` = `{ date: 'YYYY-MM-DD', picks: [int|null ×5], played, best }`.

- [ ] **Step 1: Write the failing test** `frågesport page aims at "frågesport" and links in`: `builtPage('fragesport')` title and H1 match `/frågesport/i`; desc 70–160; contains `<h2>Vanliga frågor</h2>`, `src="/assets/fragesport-core.js"`; `/` and `/spel/` contain `href="/fragesport/"`; ≥600 words in `<main>` (same counting as the Ordle test).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Page:** title `Dagens frågesport – fem frågor om dagen, gratis | hjärngympa`; H1 `Dagens frågesport`; meta line (`Quiz #N · Fråga k / 5`); question card with four option buttons (full width, ≥48px, `.pill` style); after a pick: ✓/× on the picked and correct options, the `why` text and a `Källa` link, then a `Nästa fråga` button (no auto-advance). Result panel (`.result`): score, ✅/❌ row, streak line, share button, countdown to Swedish midnight, one `ad-336x280` slot mounted via `mountAd` after the panel opens. Prose: så spelar du, om frågorna (sources, how they are checked), varför fem frågor, FAQ (när byts frågorna, får alla samma, var kommer svaren ifrån, hittade du ett fel → /kontakt/). JSON-LD `WebApplication` like Ordle's.
- [ ] **Step 4: Script:** load the bank, compute today with `swedishDate(new Date())`; restore `picks` if `date` matches; ignore taps while a question is answered (Review Focus 3); on the fifth answer call `markPlayed(panel)` once and show the panel; returning after completion shows the panel directly.
- [ ] **Step 5: Links:** game card on `/` and `/spel/` next to Dagens ord/Ordle (glyph `?`).
- [ ] **Step 6: Run** `python3 tools/build.py && node --test tools/test.js` → all PASS.
- [ ] **Step 7: Browser check** (Playwright, `NODE_PATH=~/github/lydmarkets-qa/node_modules`) at 360px and 1280px: answer 2, reload → resumes at question 3; double-click an option → counted once; finish → panel, share text has no answers; `timezoneId: 'America/New_York'` at 20:00 local on 2026-12-21 → quiz #2 (Swedish date 12-22). No console errors from our scripts.
- [ ] **Step 8: Commit** `feat: add the dagens frågesport page`

### Task 4: Batches 2–5 (to 365+), review, ship

**Files:**
- Modify: `site/data/fragesport.json`

- [ ] **Step 1:** Write and fact-check batches 2–5 exactly as Task 2 Steps 2–3 (75 each → 375 questions = 75 days), appending only. Run the bank tests after each batch; commit each batch `feat: add frågesport questions <from>–<to>`.
- [ ] **Step 2: Final review** by a fresh reviewer (code + a 25-question random sample re-fact-checked against sources).
- [ ] **Step 3:** Set the epoch constant to the ship date (tests pass explicit epochs, so they stay green), `git.sh push-pr`, merge after CI, confirm `https://hjarngympa.se/fragesport/` serves the title and today's quiz (mind the 10-minute Pages cache), remove the worktree.
- [ ] **Step 4:** Record in project memory: launch date, bank size, run-out date (`2026-12-21 + floor(len/5) days`), and that the next batch is due ~3 weeks before it.
