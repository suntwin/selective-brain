# 🦄 Selective Brain

Siyonah's sparkly daily practice app for the Victorian Selective Entry High School exam (sitting ~June 2027).

**The daily loop**
1. **Check in (1 min):** energy, mood and time available set today's size: Full, Normal, Light or Rest.
2. **Drill:** questions built from the Obsidian vault, with an exam-style countdown and a pace marker ("2 ahead of exam pace"). XP for every answer, a speed bonus and a streak.
3. **Fix-it:** each wrong answer gets a reason (concept, careless, misread, time) and a one-line fix in her own words. Each one becomes a card in her **Mistake & Technique Notebook**.
4. **Recall:** notebook cards come back after 1, 2, 4, 7, 14 and 30 days until they're mastered.
5. **Back to the vault:** Parent Hub → Export gives Markdown results for `Practice/Results/`. Claude then updates `Mistake_Tracker` and `Maths_Brain` and builds the next drill.

---

## One-time setup (about 20 minutes)

### 1. Supabase
1. https://supabase.com → **New project** (any name, e.g. `selective-brain`). Region: Sydney.
2. **SQL Editor → New query**: paste all of `supabase/schema.sql` and **Run**.
3. **Authentication → Users → Add user** twice, ticking **Auto Confirm User** each time:
   - Siyonah: her email (or something like `siyonah.brain@gmail.com`) plus a password she can type.
   - You: `nitesh.chawla@atturra.com` plus a password.
4. **SQL Editor**: open `supabase/seed_family.sql`, replace `siyonah@example.com` with her email, and **Run**. The last line should list both profiles.
5. **Project Settings → API**: copy the **Project URL** and the **anon public** key. Never use the `service_role` key in the app.

### 2. GitHub
```bash
cd selective-brain
git init && git add . && git commit -m "Selective Brain v1"
gh repo create selective-brain --private --source . --push     # or create it on github.com and push
```

### 3. Streamlit Community Cloud
1. https://share.streamlit.io → **Create app** → choose the `selective-brain` repo, branch `main`, file `app.py`.
2. **Advanced settings → Secrets**, then paste:
   ```toml
   SUPABASE_URL = "https://xxxx.supabase.co"
   SUPABASE_ANON_KEY = "eyJ..."
   ```
3. Deploy. Bookmark the URL on her laptop.
4. Log in as yourself → **Parent Hub → Publish a drill** → upload `drills/2026-10-04_sparkle_start.json`.

> Without secrets the app runs in **demo mode**, which stores data in a local file. Use it for trying things out, never for real use on Cloud: Cloud deletes local files whenever the app restarts.

### Run locally
```bash
pip install -r requirements.txt
streamlit run app.py          # demo mode, or add .streamlit/secrets.toml for Supabase
```

---

## Making new drills (from the vault)

Ask Claude, in the *Siyonah Selective Brain* project with the vault folder connected, something like:
> "Build tomorrow's 40-min maths drill from the vault, focusing on what she missed in the last export."

Claude writes `Practice/App_Drills/<date>_<name>.json` into the vault. Upload it in **Parent Hub → Publish a drill**.

### Drill JSON format
```json
{
  "id": "2026-10-04_sparkle_start",
  "title": "Drill 1 · Sparkle Start ✨",
  "drill_date": "2026-10-04",
  "pace_seconds": 90,
  "focus": ["Indices", "Final-answer check"],
  "source_note": "Maths_Brain priorities + Mistake_Tracker",
  "questions": [
    {
      "id": "ind1",
      "type": "mcq",
      "topic": "Indices",
      "difficulty": 2,
      "stem": "Simplify (x³)⁴",
      "options": ["x⁷", "x¹²", "x⁸¹", "4x³"],
      "answer": 1,
      "explanation": "Power of a power: multiply the indices…",
      "technique": "Power of a power → MULTIPLY.",
      "trap": "Adding the indices",
      "source": "Mistake_Tracker 2026-03-09"
    },
    { "id": "n1", "type": "numeric", "topic": "Fractions", "stem": "3/4 of 20 = ?", "answer": 15, "tolerance": 0.01, "unit": "" }
  ]
}
```
### Word problems (`"type": "word"`)
She works on paper, then types the final answer for each part. Every part is auto-marked: a fraction like `5/8`, a mixed number, `$`, `%`, a unit such as `45 L`, and commas are all accepted. After answering she sees which parts were right, and the review shows the full worked solution.
```json
{
  "id": "w1", "type": "word", "topic": "Ratio_Proportion", "difficulty": 3,
  "stem": "A bakery sells cupcakes and muffins in the ratio 5 : 3. On Monday it sold 120 more cupcakes than muffins.",
  "parts": [
    {"label": "a", "prompt": "How many muffins were sold?", "answer": 180},
    {"label": "b", "prompt": "What fraction were cupcakes?", "answer": 0.625, "display": "5/8"},
    {"label": "c", "prompt": "Simplest ratio of cupcakes to total?", "accept": ["5:8", "5 : 8"]}
  ],
  "solution": ["Difference 2 units = 120, so 1 unit = 60", "…"],
  "asks_for": {"prompt": "What does part (c) want?", "options": ["…", "…"], "answer": 1},
  "seconds": 270
}
```
- `accept` holds text answers such as ratios or times. `display` controls how the answer is shown. `unit: "$"` shows `$108`.
- `asks_for` is optional. It's a "what is this question really asking?" check before she answers, worth +3 XP. It trains the habit of answering the wrong quantity.
- `seconds` is the time allowed. The default is 90 s per part, with at least 2 parts.
- XP: +6 per correct part, +6 if all parts are right, plus the usual speed bonus.

- `answer` for MCQ is the **0-based index** of the right option. Options are shuffled per attempt unless `"shuffle": false`.
- `topic` must be one of: Fractions, Ratio_Proportion, Percentages, Indices, Algebra, Angles_Geometry, Circles_Composite_Shapes, Statistics_Probability, Speed_Distance_Time, Money_Measurement, Number, Quantitative_Reasoning. These match the vault's `wiki/Topics/` pages.
- Session sizes serve 100%, 75% or 40% of the questions (Full, Normal, Light). The time limit is questions × `pace_seconds`.

## Mistake Map (Parent Hub → 🗺️ Mistake Map, Notebook → 🎯 My focus)

Claude builds the map from every test mistake in the vault and saves it as
`Practice/App_Insights/<date>_mistake_map.json`. Upload it in **Parent Hub → 🗺️ Mistake Map → Update the Mistake Map**.
Uploading again replaces the old map. The format is described at the top of `sb/insights.py`.

- **Parent view:** ranked problem areas, with an "In the app" column showing her live accuracy per topic. Also how she loses marks, cross-topic habits, and the full filterable list.
- **Her view (🎯 My focus):** her top 4 focus areas with tips and progress bars, wins so far, and "super-power habits" she can add to her notebook with one tap (+XP).
- **One-time setup:** run `supabase/003_mistake_map.sql` in Supabase → SQL Editor. It creates the `insights` table. New installs get it from `schema.sql`.

## English: Reading, Verbal Reasoning and Writing (added 2026-10-08)

The SEHS exam has three blocks: Maths + Quantitative Reasoning (60 min), Reading + Verbal Reasoning (55 min), and Writing (40 min, 2 tasks). Drills now carry a top-level `"subject"`: `Maths` (the default), `Reading`, `Verbal`, `Writing` or `English`. The drill picker shows a subject filter, and the Topic Map has one row per subject.

- **Reading:** put the passages at the top level, `"passages": {"id": {"title", "kind", "text", "source"}}`. Each question then names its passage with `"passage": "id"`. On a laptop the passage shows in a scrolling box beside the question; on a phone it shows above. The review screen, Past drills and notebook cards let her re-read the passage.
- **Writing:** use `"type": "writing"` with `stem` (the task), `seconds` (e.g. 1200), `tips` [..] and `checklist` [..].
  - She writes in a text box, ticks the checklist, and hands it in for +20 XP, plus 2 XP for each item she ticked.
  - Writing isn't marked right or wrong (`correct` = null). Scores, accuracy and the topic map skip it.
  - The vault export has a "Writing (for Claude to mark)" section with the full text.
  - Claude marks it with `wiki/English/Writing_Rubric.md` in the vault.
- **New topics:**
  - Reading: `Reading_Retrieve`, `Reading_Infer`, `Reading_Vocab`, `Reading_Purpose`.
  - Verbal: `Verbal_Vocabulary`, `Verbal_Analogies`, `Verbal_Classify`, `Verbal_Codes`, `Verbal_Logic`.
  - Writing: `Writing_Creative`, `Writing_Persuasive`.
- **Build scripts:** `tools/build_english_NNN.py` (the first one is the baseline pack: Verbal, Reading and Writing).

## Test Review (added 2026-10-12)

Sidebar → 📝 **Test Review** (her login). After she gets a paper test back, she opens the test PDF and the answer sheet and logs every mark she lost.

- **Start:** test name, date, source (School test / Practice paper / Mock exam), exam block, score / out of, ran out of time.
- **One card per lost mark:** question number, marks lost, topic, then guided "why did I lose it?" questions that set the loss type: 🧩 method gap, 👀 misread, 🎯 right working but wrong final answer, 🙈 calculation slip, ⏭️ skipped, ⏰ ran out of time (same types as the Mistake Map). Then "how sure was I?" (😎 / 🤔 / 🎲), what I did, what I should do next time, and optional 📒 notebook card and 🗣️ talk-with-Papa.
- **🍀 Lucky guesses:** questions she got right but wasn't sure about.
- **Fixing mistakes in her log:** ✏️ on any logged card opens an edit form (question, marks, topic, reason, confidence, notes, talk flag, lost ↔ lucky). 🗑️ asks before removing, and also removes the linked notebook card. "✏️ Fix the test details" edits the name, date, score etc. Edits give no XP and keep the redo schedule. Changing the reason clears Papa's re-tag and puts the test back to "to check". Finished tests: 📊 My tests → Open to add more ✏️.
- **Summary:** marks lost split into ✨ easy marks to win back (misread / final answer / slip), 📚 marks to learn (method / skipped) and ⏰ time marks.
- **🔁 Redo list:** every entry comes back for a fresh redo on paper after 3 days, then 14 days. Two clean redos = ✅ fixed. "Still tricky" resets it to 3 days. Home shows a card when redos are due.
- **Parent Hub → 📝 Test Reviews:** trend chart per test, topic × reason table, a warning for wrong answers she was sure about, re-tag any entry (Papa's tag wins), notes she can see, "talked ✅", and "I've checked her tags".
- **Export to vault** now also writes `TestReview_<date>_<test>.md` with ready-made `Mistake_Tracker` lines.
- **XP:** +5 per lost mark logged, +3 per lucky guess, +15 for finishing a review, +6 per right redo, +10 when fixed, +2 for a try. Badges: 🕵️ Test Detective (3 reviews), 🔁 Comeback Kid (10 fixed).
- **One-time setup:** run `supabase/005_test_review.sql` in Supabase → SQL Editor (creates `tests` and `test_mistakes`). Code: `views/test_review.py`, `sb/testlog.py`.

## Exam mode (added 2026-10-11)
Drills now work like the real exam: no right/wrong while she plays. A numbered question map (✅ answered · 🚩 flagged · ⭕ blank) jumps to any question; ◀ Back / Next ▶ and pre-filled answers let her change anything; 🚩 **Flag to check** marks the doubtful ones. **Check & submit 🔎** shows the flagged / unanswered list with Open ✏️, and only **Submit my drill ✅** marks it and shows the score, every answer and Fix-it. Answers save straight away, so Pause/Resume keeps them (flags don't survive a reload). Code: `views/drill.py`.

## My Routine + Reward Shop (added 2026-10-19)
Her weekly timetable (worked out with Mum on paper) lives in the app, earns XP, and the XP buys books and tennis treats.

- **🗓️ My Routine** (sidebar, both logins):
  - **📅 Today:** each block with time, XP and status. She taps **✅ Done!** and the XP lands in her wallet straight away (plus +15 when the whole day is done and +50 for the whole week). **↩️ Undo** gives it back if she tapped by mistake. **Skip…** asks for a reason. She can also tick yesterday's blocks. A parent sees **Not done ❌** (takes the XP back, and any bonus that no longer holds) and **Excuse 🌿** (no XP, but counts for bonuses) on the same screen.
  - **🗓️ My week:** Mon–Sun grid with ⭕ ⏳ ✅ ⏭️ 🌿 ▫️, blocks confirmed, whole days done, routine XP.
  - **✏️ Change my routine:** per day: edit ✏️ or remove 🗑️ a block, ➕ add a block (several days at once, start/end or "no set time", kind, name, "only if needed"), 📋 copy a day, ↩️ restore the paper timetable. Removing only hides a block, so past ticks stay.
- **XP (Parent Hub → 🗓️ Routine & rewards → ⚙️ XP rules):** in line with Aadiv's Banana Quest: **1 XP a minute** for every activity (max 120 from minutes per block), **+10** per tennis or swimming session, **+20** per tennis match; blocks with no set time get a flat amount (match 80). Each activity's XP per minute, max, bonus and no-set-time XP is editable in a table (with a "60 min =" preview and a "back to Banana Quest defaults" button). Whole day +15, whole week +50, tick up to 1 day back. Her current timetable ≈ 1,600 XP a week. The switch **"XP the moment she ticks"** is ON by default; turn it off to go back to parent-confirms-first.
- **🎁 Reward Shop** (sidebar): wallet = all XP earned − swaps waiting − swaps given (levels use lifetime XP, so spending never drops a level). 🛍️ Shop by 📚 Books / 🎾 Tennis / 🍦 Treats with 🎯 pin-a-goal (savings bar on Home); book rewards ask "which book?" (from her 📝 wishlist or typed). 📦 My swaps (cancel while waiting). 📚 **My bookshelf**: a spine for every book earned. 📝 **Book wishlist** for Mum and Papa to see.
- **Parent Hub → 🗓️ Routine & rewards:** ✅ Her ticks (last 7 days, **Take back** any; when approval is switched on, also a to-confirm list with **Confirm all**), 🗓️ Her week, 🎁 Rewards (hand over 🎁 / decline with refund, her wishlist, and the shop catalogue as an editable table: emoji, title, category, cost, ask book, show), ⚙️ XP rules. A banner on top of Parent Hub says when something is waiting.
- **Starter shop:** bedtime reading 150 · library trip 250 · bookmark set 400 · reading night-in 500 · bookshop + hot chocolate 600 · paperback 1,200 · hardback 2,000 · series box set 5,000 · tennis balls 300 · overgrips 350 · hitting session with Papa 400 · headband/wristbands 700 · live pro match 4,000 · weekend treat 300.
- **Badges:** 🗓️ Routine Rockstar (30 blocks confirmed), 🏰 Whole Week Hero, 🐛 Bookworm (first book), 📚 Library Legend (5 books).
- **One-time setup:** run `supabase/006_routine_rewards.sql` in Supabase → SQL Editor. It adds `profiles.reward_goal`, the tables `routine_blocks`, `routine_logs`, `rewards`, `redemptions`, `book_wishlist`, a policy that lets a parent pay XP into her `xp_events`, and loads her paper timetable + the starter shop. Mum can use Papa's login, or get her own parent login (add the auth user, then a `profiles` row with role `parent` in the same family).
- **Code:** `sb/routine.py`, `views/routine.py`, `views/shop.py`; test `tools/e2e_routine.py`.

## Word Power: vocabulary (added 2026-11-02)

Sidebar → 📖 **Word Power** (Papa: 📖 Her Words, plus Parent Hub → 📖 Vocab). This is the teacher's list (Masterclass Tuition, 1,200 entries: 1,196 words after merging 4 duplicates), learned **15 new words a day, every day**, with spaced reviews that get harder each time.

- **Word bank:** `vocab/vocab_bank_2026-11-02.json` (kind `vocab_bank`). Claude checked every definition (77 corrected from the PDF, each with a `fix_note`) and added part of speech, an original example sentence, synonyms, antonyms, a memory hook, a word that's easily confused with it, and a priority (1 = likely in SEHS reading/verbal, 3 = rare). Words are ordered by priority with the letters mixed. The 8 words not suitable for her age come last, with neutral definitions.
- **Loading:** after running the SQL, open Parent Hub → 📖 Vocab and click **Load the word list**. Reloading or uploading a new bank keeps her progress.
- **Daily session (about 10–15 min):** reviews due today first, then 15 new words (a learning card, then a quick check), then a wrap-up on today's words. A wrong answer comes back once at the end. New words drop to 10 when 40+ reviews are due, and to 5 when 60+ are due.
- **Stages:** 1 meaning (next day) → 2 pick the word (3 days) → 3 fill the gap in a sentence (7) → 4 synonym or opposite (14) → 5 spell it from the meaning (30) → 6 mastered (60, then 90). A wrong answer sends the word back to stage 1. 3 slips = 🧩 tricky word, which prompts her to write her own sentence and save it to the notebook.
- **🏆 Weekly test:** 20 questions in mixed styles (this week's words plus older ones), no hints until the end. Opens every 7 days once she has met 20 words.
- **📚 My words:** browse by Tricky / Learning / Strong / Mastered / Coming up, search, and make notebook cards.
- **XP:** new word 2, review 1, spelling 2, wrap-up/retry 1, today's words done 10, weekly test 20 (+1 per right answer). Badges: 📖 Word Collector (100), 🪄 Word Wizard (500), 🏅 Lexicon Legend (100 mastered), 🔤 Word Streak (7 days), 🌟 Word Marathon (30 days).
- **Parent Hub → 📖 Vocab:** words met, mastered, tricky, 7-day accuracy, word streak, projected finish date, the last 14 days, tricky words, where she slips, and settings (new words per day, 5–25; reload/upload the bank).
- **One-time setup:** run `supabase/007_vocab.sql` (tables `vocab_words`, `vocab_progress`, `vocab_reviews`; also appended to `schema.sql`). Code: `sb/vocab.py` (engine), `views/vocab.py` (pages). `sb/store.py` gained `select_all` (paged, because Supabase returns 1,000 rows max), `upsert_many` and a `gte` filter.

## Where things live
| | |
|---|---|
| `app.py` | Login and navigation (child pages vs parent pages) |
| `views/` | `home` (check-in, plan, topic map), `drill` (player, timer, fix-it), `routine`, `shop`, `notebook`, `stars`, `parent` |
| `sb/gamify.py` | XP rules, levels, streak (rest days allowed), badges, spaced-recall intervals |
| `sb/drillspec.py` | Drill validation and the Markdown export for the vault |
| `sb/store.py` | Supabase backend, plus a local JSON backend for demo mode |
| `supabase/` | Schema with Row Level Security (each family sees only its own rows) |
| `tools/` | `build_drill_001.py` (how Drill 1 was generated and answer-checked), `e2e_test.py` |

## Tweaking the game
All XP values, level names and badges are at the top of `sb/gamify.py`. The exam date is the `exam_date` field on her profile row (currently the estimate 2027-06-19). Update it when ACER publishes the 2028-entry dates.
