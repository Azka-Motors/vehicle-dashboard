# Azka Motors Vehicle Dashboard — Master AI Improvement Prompt

Copy everything below into GitHub Copilot, ChatGPT, Claude, Gemini, or another coding AI.

---

You are a senior full-stack engineer, product designer, QA tester, and data-quality auditor. Improve the existing Azka Motors vehicle-dashboard repository. Do not start from zero unless the existing code is truly unusable. First inspect the whole repository, understand the current architecture and data files, run existing tests, reproduce problems, then make careful, tested improvements.

## 1. Repository and scope

- Repository: `Azka-Motors/vehicle-dashboard`
- Live app: https://azka-motors.github.io/vehicle-dashboard/
- This is Peace's private cars-hunting dashboard for Azka Motors USA.
- Work only in this repository.
- Never modify Peace's other GitHub repositories, business website, Azka Mobiles phone dashboard, or unrelated files.
- Never commit secrets, tokens, passwords, PINs, private seller messages, phone numbers from private threads, or credentials.
- Never bid, buy, reserve, deposit, message sellers, or contact anyone. This app is search, filter, rank, and report only.
- Facebook/OfferUp seller messaging is currently PAUSED after a Facebook Marketplace identity-confirmation warning. Do not add automated seller messaging. HOT deals may be shown/reported with a draft only. Resume messaging only if Peace explicitly says identity confirmation is complete and gives a new limit.

## 2. Business purpose

Peace buys accident/problematic and good-value cars in the USA for Azka Motors. He has a dealer license. The dashboard must help him find real, available, correctly classified cars quickly on a phone, without dealer/finance bait, parts, sold cars, duplicates, wrong distances, missing photos, or confusing navigation.

Primary search area:
- Within a strict known distance of 800 miles from ZIP 30168 (Austell, Georgia).
- Unknown distance must be excluded from main results.
- Minimum model year 2006. Exclude verified year below 2006. Unknown year must be clearly flagged: “Year unknown — verify 2006 or newer before buying.”

Main vehicle scope:
- Toyota Prius 2010–2016
- Toyota Prius / Prius Prime 2017+
- High-trim Prius preferred: Prime Advanced, Prime Limited, Prime XLE, Prime XSE, Four, Four Touring, XLE, Limited
- Lexus CT 200h
- Toyota 4Runner 2006+, especially V6 4x4
- Lexus LX 570, especially accident/problematic
- 2022–2027 BMW, Lexus, Mercedes-Benz, and Toyota Corolla/Corolla Cross that are wrecked, salvage/rebuilt, accident-damaged, not running, or have engine/transmission/mechanical problems
- Honda Accord must NOT be searched, added, or shown in this app unless Peace explicitly reverses that instruction.

Preferred cars:
- Accident/problematic higher-trim cars at good prices
- Private sellers for non-auction listings
- Whole cars only
- Clear title status, damage/problem, mileage, distance, listed time, price, and source

## 3. Sources

Use and clearly label every source actually checked:
- Facebook Marketplace
- OfferUp
- Copart
- IAA
- Craigslist
- eBay Motors
- GovDeals or similar only if genuinely integrated and verified
- Auction mirrors only as secondary evidence, never presented as official source

For every source show:
- Last successful check time in America/New_York
- Fresh, stale, blocked, empty, or not checked status
- Raw found count and kept count when available
- Reason if blocked/stale

Never claim “checked everywhere,” “fresh,” “live,” “fixed,” or “done” unless verified. A failed/blocked source must be labelled honestly and previous rows must be labelled stale, not silently presented as fresh.

Mirror rules:
- Official Copart/IAA link is primary; mirror link is secondary.
- Mirror/indexed bid is never a verified current bid or final sold price.
- Label mirror price, title, damage, mileage, and auction time as mirror/indexed and “verify on official lot page.”
- Never state a mirror sold price as Copart-confirmed.

## 4. Data files and sync safety

Current important files include:
- `index.html`
- `sw.js`
- `data/facebook.json` — Muse-synced listings, Verify, Sold, parts-excluded, source status, sanitized HOT-deal alerts
- `data/listings.json` — generator/search listings; do not overwrite it casually. Fix the generator/filter instead.
- `scripts/search.py`
- `scripts/sync_facebook.py`
- `scripts/listing_rules.py`
- tests under `scripts/` and `tests/`

Sync requirements:
- Merge fresh + existing listings; fresh verified data wins.
- Never drop Verify, Sold, parts-excluded, luxury-wrecked, or HOT-alert data during a sync.
- Dedupe by stable listing ID, URL, VIN when available, and auction lot number.
- Preserve explicit Sold cars in Sold tab.
- Preserve Facebook not-returned cars in Verify tab until rechecked.
- Preserve parts-excluded records/count.
- Preserve per-source stale status.
- Verify counts before and after sync.
- Verify `data/listings.json` hash is unchanged when a sync is supposed to update only `data/facebook.json`.
- Upload only intended files. Show commit/file list in the final report.

## 5. Classification rules — critical

### Main page
Main/Best deals may contain only:
- Whole cars
- Model year 2006 or newer, or unknown year clearly flagged
- Known distance ≤800 miles from ZIP 30168
- Available or clearly labelled Pending
- Private sellers for non-auction listings
- No dealer/finance/down-payment/monthly-payment/no-credit/enganche bait
- No individual component listings; part-out whole vehicles are okay and must be labelled
- No explicit Sold cars
- No Facebook not-returned/status-unknown cars

### Sold tab
- Only cars explicitly marked Sold, ended, closed, removed, or out of stock by the original source.
- Disappearance alone is never Sold.
- Sold cars must not appear in main, model tabs, Best deals, Latest, HOT, or Newest main results.
- Keep photo, price, listed/sold information, source, and link when available.

### Verify tab
Move to Verify, not Sold, when:
- Facebook details/search does not return the listing and status is unknown
- Seller appears dealer-like/repeat seller and private status is not verified
- Listing may be a part, bait, scam, duplicate, or incomplete
- Title, year, distance, price, or whole-car status needs verification

If it returns Available/Pending, restore to main. If explicitly Sold, move to Sold.

### Parts exclusion
Individual component-for-sale listings must never be main/Best/Latest/HOT. Part-out WHOLE vehicles are okay (Peace 2026-12-31): keep them in main, label “Part-out vehicle — verify complete vehicle/title/price is for the whole vehicle,” and do not HOT-rank them unless whole-vehicle price/title are verified. Examples of individual components:
- Brake booster, hybrid battery, engine, transmission, bumper, door, wheel/tire, seat, headlight, catalytic converter, inverter, ABS pump, fender, hood, mirror, radio, charger, key fob

Important distinction:
- “2015 Prius brake booster for sale” = individual part, exclude from main.
- “2012 Prius part out / parts car / for parts” = part-out vehicle, okay in main with part-out label; verify seller will sell complete vehicle and price is not per-part.
- “2015 Prius, needs brake booster” = whole problem car, keep.
- “Needs hybrid battery,” “bad transmission,” “engine problem” = whole car, keep if otherwise eligible.

Low-price rule:
- Non-auction listings at $500 or less are likely part/bait: move to Verify unless explicit part-out-vehicle/whole-car wording verifies the complete vehicle; even then flag low price and never HOT without verification.
- Non-auction $501–$999: flag very-low-price, cap deal score, never HOT.
- Auction low current bid is exempt from the low-price rule, but score must be capped, labelled “Current bid — not final, fees extra,” and never HOT based only on current bid.

### Dealer/finance exclusion
Exclude or move to Verify:
- Dealers and dealer-like repeat sellers
- Down payment, monthly payment, financing, no credit, enganche, “$X down,” “payments from,” lease, rent-to-own
- Placeholder prices such as $1, $123, $1,234, $12,345 when clearly not real asking price
- Stock-number/dealer inventory language, many similar cars from same seller, dealership name/address/hours

Verify seller type before ranking. Do not call a seller private without evidence.

## 6. Tabs and navigation

Keep navigation clean, professional, mobile-first, and easy for a non-technical user.

Required tabs/sections:
- All cars
- Prius
- 4Runner
- CT 200h
- LX 570
- 💥 2022+ Wrecked
- 🔔 Replies
- ⚠️ Verify
- ✅ Sold

Rules:
- Tab counts must be accurate and consistent.
- Tab counts must not change incorrectly when Auction/Non-auction filter changes; explain filtered result count separately.
- 💥 2022+ Wrecked appears before Verify and its cars also appear in All cars.
- Lexus luxury-wrecked cars must not be filed into CT 200h unless they are actually CT 200h.
- No duplicate count strips, internal notes, clutter, or confusing repeated sections.
- Large tap targets, readable text, no horizontal page overflow on phone.
- Sticky navigation must not cover cards or controls.
- Every button must visibly work. No dead buttons.

Sale-type control:
- All types
- Auction
- Non-auction
Counts for each must match the current tab/filter logic and be explained clearly.

## 7. Sorting — must be obvious and correct

Provide visible quick-sort buttons plus a full sort dropdown:
- 🔥 Best deals first
- 🆕 Newest first
- 📍 Nearest first
- 💲 Lowest price
- 💲 Highest price
- Year newest
- Nearest + newest together
- Best profit/deal score if supported

Requirements:
- One global sort choice across all tabs. Selecting Newest on All cars must remain Newest on Prius, 4Runner, Wrecked, Verify, and Sold until Peace changes it.
- Active sort button must be clearly highlighted.
- Every card shows rank `#1`, `#2`, `#3` and current sort name.
- Changing sort resets pagination/show-more and scrolls to the first result.
- Results header states count, active sort, active filter count, and any important limitation.

Newest first:
- Sort by verified source `postedAt` descending.
- `postedAt` requires a verified source field and `postedAtSource`.
- Fetched/synced time is not listed time.
- Cars with no source listed time go after all timed cars and are labelled “Listed time not shown by source.”
- Header must state, for example: “581 cars · Newest first · 367 with listed time first, 214 time-not-shown after.”
- Tie-break by nearest distance, then lowest price.

Nearest first:
- Sort by known `distanceMiles` ascending from ZIP 30168.
- Unknown distance never appears in main and never sorts first.
- Tie-break by newest listed time, then lowest price.
- Distance must be labelled approximate when based on city/location.
- Do not invent exact distance from an imprecise city.

Best deals:
- Explain deal score in plain language.
- Score must consider price vs market, year, trim, mileage, title, damage/problem, distance, listed age, photo availability, seller type, and risk.
- Auction current bid must be capped and cannot become HOT only because bid is currently low.
- Individual parts, dealer/finance, sold, verify, placeholder-price, and scam/bait cars cannot be HOT. Part-out vehicles cannot be HOT until complete-vehicle sale, title, and whole-vehicle price are verified.

Price sorts:
- Unknown/placeholder price goes last, never first.
- Auction bid must be labelled not final/fees extra.

Year sort:
- Newest model year first; unknown year last and flagged.

## 8. Filters and search

Filters must work together and show active-filter count:
- Search title, city, state, source, lot number, VIN if public in listing, trim, damage, title status
- Auction / Non-auction
- HOT only
- Listed ≤24 hours
- Problem/accident
- High trim
- With photo
- Has phone only when phone is publicly shown in the listing
- Auction ending ≤3 days
- Source
- Title status
- Maximum price
- Maximum distance
- Saved only
- Clear all filters

Rules:
- A maximum price/distance filter excludes unknown values because they cannot be verified under the cap.
- Persisted filters must be visible; Peace must never wonder why cars disappeared.
- Empty state must explain likely filter cause and offer Clear filters.
- Search must find listing ID/lot/code with or without spaces/hyphens where applicable.

## 9. Listing cards

Every card must show, when available:
- Rank in current sort
- Real listing photo, clickable to listing
- Price or auction current bid with “not final, fees extra”
- Year, make, model, trim
- City/state and approximate distance from ZIP 30168
- Listed date/time in ET plus age, or “Listed time not shown by source”
- Source
- Available/Pending/Sold/Verify status
- Mileage or “Mileage not stated”
- Title status
- Damage/problem
- Auction end date/time in ET and lot number
- Seller type and rating when verified
- Deal score/HOT badge with reason
- Open listing button
- Save, Share, Hide buttons that work

Photo rules:
- Use actual listing photos, not sample/model photos presented as actual.
- Facebook signed photo URLs expire; refresh them every sync from the source output that contains real signed URLs.
- Missing/expired photo must show a clean clickable placeholder, not a broken image.
- Report photo coverage by source and count expiring within 48 hours.
- Do not use a photo from a different car.

Listed-time rules:
- Show exact ET date/time and age only when verified.
- Never use fetched/synced time as listed time.
- Future/impossible listed times must be flagged or treated unknown.

Price rules:
- Placeholder price must not be shown as real.
- Finance/down-payment amount must not be shown as full price.
- Auction all-in cost only when fees/tax/tow assumptions are verified and labelled; otherwise show current bid + fees extra.
- Peace has a dealer license; dealer tax-exempt all-in estimates must state assumptions.

## 10. 2022+ Wrecked section

Include model years 2022–2027:
- BMW
- Lexus
- Mercedes-Benz
- Toyota Corolla and Corolla Cross

Condition must be at least one:
- Wrecked/accident/collision damage
- Salvage/rebuilt/total-loss title
- Airbags deployed
- Not running/no-start/stationary
- Engine/transmission/mechanical problem

Exclude:
- Clean normal cars with no damage/problem
- Dealer/finance bait
- Parts
- Certificate of Destruction / not repairable for road use, unless Peace explicitly asks to see them in Verify
- Distance over 800 miles or unknown distance from main

Alert/report every new 2022+ Wrecked car with title, price/bid, damage, title, distance, auction end ET, official link, and mirror label if applicable. Do not duplicate alerts.

## 11. HOT deals and Replies

HOT eligibility:
- Fresh-verified Available
- Private seller for non-auction
- Whole car, 2006+
- No parts/finance/dealer/bait/scam signals
- Strong price/value after risk, distance, title, damage, and mileage

Messaging is paused. Show HOT deal and a unique draft for Peace; do not send.

Draft must ask:
- Still available?
- Title in seller name? Clean/salvage/rebuilt?
- Accident, warning lights, hybrid/engine/transmission problems?
- Lowest acceptable cash price?
- Pickup area and time?

No offer, deposit, meetup, pickup, payment, or phone commitment without Peace approval.

Replies tab privacy:
- Public dashboard may show only platform, count, status, car title/link/price/city.
- Never publish seller name, phone, thread/message ID, thread URL, or reply text in the public repo/app.
- Full reply details go privately to Peace in chat only.

## 12. Performance, cache, and PWA

- App must load fast on iPhone and Android.
- Pagination/show-more must not break sorting/filtering.
- Service worker must update reliably; bump cache version on every code change.
- Network-first for data and app shell when online; cached fallback offline.
- After deployment, verify live GitHub Pages actually serves the new version, not only that GitHub accepted the commit.
- Provide a cache-busting live link in the final report, for example `?v=48`.
- Test phone widths around 390px and 430px, tablet, and desktop.
- No console errors, broken images, dead buttons, overlapping sticky bars, or horizontal scrolling.

## 13. Accessibility and plain language

- Short, clear labels. Peace is task-first and may use the app quickly while working.
- Do not use internal jargon in the UI.
- Buttons need clear pressed/active states and aria labels.
- Color must not be the only indicator.
- Text must remain readable in light and dark mode.
- Important warnings must be visible without opening details.

## 14. Testing and acceptance checklist

Before claiming fixed/done, run and report:
- Existing Python tests
- Existing Node tests
- JavaScript syntax check
- Sort tests: Best, Newest, Nearest, price low/high, year, unknown values last, global sort across tabs
- Filter tests: tab + sale type + search + price + distance + HOT + photo + listed24
- Classification tests: sold, verify, parts, whole problem car, dealer/finance, placeholder price, pre-2006, Accord excluded, distance unknown/>800
- Count tests: All, model tabs, Wrecked, Verify, Sold, Auction, Non-auction
- Photo tests: missing/expired/placeholder, coverage count
- Privacy test: no seller name/phone/thread/reply text in public HOT alerts
- Data tests: duplicates, missing required fields, invalid dates, future listed times, invalid distance/price/year
- Mobile layout check
- Live Pages check after deploy

Manually verify first 10 results for:
- Newest first: listed times strictly descending; time-not-shown only after timed cars
- Nearest first: distances strictly ascending; ties newest first
- Lowest price: real prices ascending; placeholder/unknown last
- Best deals: no parts/dealer/finance/sold/verify/HOT auction bait

## 15. Work method

1. Inspect repository and current live app.
2. List bugs found, ranked by user impact.
3. Make the smallest safe changes that fix root causes.
4. Do not rewrite working parts without reason.
5. Preserve data and user rules.
6. Add/update tests for every bug fixed.
7. Run all tests.
8. Deploy only intended files.
9. Verify live app and counts.
10. Report honestly what was checked, what could not be checked, stale/blocked sources, and remaining risks.

Never say “fixed,” “best,” “error-free,” “checked everywhere,” or “live” without evidence. If something cannot be verified, say exactly what remains unverified.

## 16. Final report format

Report in short clear sentences with complete details:

- What was wrong
- What changed, file by file
- Tests run and results
- Live link with cache-busting version
- Current counts: All, Prius, 4Runner, CT 200h, LX 570, 2022+ Wrecked, Verify, Sold, Replies
- Photo coverage and expiring-photo count
- Source freshness: fresh/stale/blocked/empty for each source
- First 5 Newest cars with listed ET time
- First 5 Nearest cars with distance/city
- Any HOT deals, draft only, messaging paused
- Remaining problems or unverified items
- Next recommended improvement, only if useful

Do not omit details. Do not give a one-line “done” answer.

---

# Complete Requirements Addendum

## 17. Current known state to verify, not assume

As of 2026-12-31 afternoon ET, the last reported sync had approximately:
- Main: 581 cars
- 💥 2022+ Wrecked: 39
- Verify: 188
- Sold: 122
- Parts-excluded count: 47
- Replies: 5 messaged, 1 replied
- Main photo coverage: about 97.1%
- Facebook and OfferUp refreshed; Craigslist/Copart/IAA/eBay direct search may be stale/blocked and must be labelled honestly

These numbers change every sync. Recompute from current data. Do not hard-code them.

Known recent problems to regression-test:
- Newest/Nearest sorting looked wrong because sort was per-tab, active sort/rank was not obvious, many non-Facebook cars have no listed time, and nearest ties were unclear.
- Sold/parts/finance cars previously appeared on main page.
- Facebook signed photos expired.
- Listed times were missing/wrong when fetched time was confused with posted time.
- Counts differed between tabs/filters.
- Navigation was confusing on phone.
- Facebook seller messaging triggered identity confirmation; messaging is paused.

## 18. Screen layout order

Mobile-first layout, top to bottom:
1. Header: Azka Motors Cars, ZIP/distance/year subtitle, updated time, Refresh button
2. Main tabs, horizontally scrollable, accurate counts
3. Model sub-filters only when a model tab is selected
4. Auction / Non-auction segmented control with counts
5. Sort dropdown + Filters button
6. Visible quick-sort buttons: Best, Newest, Nearest, Lowest price, Highest price, Year newest
7. Results title, count, active sort, active filters, sort limitation note
8. Section notice only when useful: Wrecked, Verify, Sold, Replies
9. Car cards, one column on phone, responsive grid on larger screens
10. Show more button with remaining count
11. Source coverage/status section
12. Search-other-websites links section
13. Help/install section

Do not place Latest/Top-3/internal strips above sorted results if they make sorting look broken. If a Latest strip exists, it must follow the same tab/filter/sort rules and be clearly labelled, or be removed.

PIN lock:
- If the existing app has a PIN lock, preserve it.
- Never put the PIN in code comments, prompt, README, commit message, or chat.
- Remembered-device behavior must work.
- Data should load only after unlock when PIN is enabled.

## 19. Search queries to cover

Facebook/OfferUp/Craigslist/eBay and other sources should cover, within 800 miles of ZIP 30168:
- Toyota Prius 2010–2016
- Toyota Prius 2017+
- Toyota Prius Prime
- Prius Prime Advanced, Limited, XLE, XSE
- Prius Four, Four Touring, XLE, Limited
- Lexus CT 200h / CT200h
- Toyota 4Runner 2006+, V6, 4x4, SR5, Limited, TRD
- Lexus LX 570 / LX570 accident, salvage, rebuilt, problem
- 2022–2027 BMW wrecked, salvage, rebuilt, engine problem, not running
- 2022–2027 Lexus wrecked, salvage, rebuilt, engine problem, not running
- 2022–2027 Mercedes-Benz wrecked, salvage, rebuilt, engine problem, not running
- 2022–2027 Toyota Corolla/Corolla Cross wrecked, salvage, rebuilt, engine problem, not running

Do not search Honda Accord for this app.

Search behavior:
- Slow, normal pace. Do not act like a bot.
- Respect platform warnings, rate limits, identity prompts, and blocks. Stop and report.
- Do not bypass login, CAPTCHA, paywall, or platform restrictions.
- Use official APIs/connectors where available.
- Record query, source, time, raw count, kept count, blocked/stale reason.

## 20. Listing data schema

Every listing should have as many verified fields as possible. Unknown stays null/unknown; never invent.

Required/important fields:
- `id` stable unique ID
- `source`, `sourceName`
- `url`, optional `mirrorUrl`
- `title`
- `year`, `make`, `model`, `trim`
- `category`: prius-2010-2016, prius-2017-2026, prius-high-trim, ct200h, 4runner, lx570, luxury-wrecked, or equivalent
- `price`, `priceLabel`, `priceType`: asking, current-bid, buy-it-now, placeholder, unknown
- `allInPrice`, `allInVerified` only when verified
- `city`, `state`, `distanceMiles`, `distanceSource`, `distanceApproximate`
- `mileage`
- `titleStatus`: clean, salvage, rebuilt, certificate-of-destruction, no-title, unknown
- `damage`, `problem`, `catch`, `flags`
- `listingStatus`: Available, Pending, Sold, Unknown
- `soldSource`, `soldAt` when explicit
- `verifyReason`, `partsExcludedReason`
- `sellerType`: private, dealer, dealer-like, unknown
- `sellerRating`, `sellerRatingCount` when verified
- `phone` only when publicly shown in listing; never private thread phone
- `imageUrl`, `photoStatus`, `photoRefreshedAt`, `imageExpiresAt`
- `postedAt`, `postedAtSource`
- `fetchedAt`, `syncedAt`, `lastCheckedAt`
- `auctionDate`, `lotNumber`, `vin` only when source publicly provides it
- `dealScore`, `hot`, `scoreReasons`
- `sellerContactStatus`, `sellerMessagedAt` sanitized only

Validation:
- Year must be plausible; verified <2006 excluded from main.
- Distance must be numeric, known, and ≤800 for main.
- Price must be numeric or null; placeholder flagged.
- Posted time must not be future; fetched time separate.
- URL must be http/https.
- Duplicate ID/URL/lot/VIN must be merged.
- No private reply fields in public data.

## 21. Deal score requirements

Deal score 0–100 must be explainable. Show top reasons, for example:
- “Low price for year/trim”
- “High trim”
- “Accident/problem discount”
- “Near ZIP 30168”
- “Listed recently”
- “Clean title”
- “High mileage risk”
- “Salvage title risk”
- “Far distance”
- “No photo”
- “Price unknown”

Score inputs:
- Price compared with similar year/model/trim/mileage/title cars
- Trim level
- Mileage
- Title status
- Damage/problem severity and repair risk
- Distance/tow cost
- Listed age
- Photo availability
- Seller type/rating
- Auction fees/tow uncertainty

Hard caps:
- Auction current bid: cap score, never HOT from bid alone
- $501–$999 non-auction: cap 40, never HOT
- Placeholder/unknown price: cap and never HOT
- Dealer/finance/parts/sold/verify: no HOT
- Certificate of Destruction: exclude main or Verify only
- No title / title not in seller name: risk flag, lower score

HOT threshold must be documented in code/tests and must not label ordinary cars HOT.

## 22. Sync cadence and reporting

- Vehicle sync runs every 30 minutes when scheduled.
- Routine success may be silent.
- Report immediately:
  - New HOT deal, draft only while messaging paused
  - New 2022+ Wrecked car
  - New seller reply, privately to Peace only
  - Source becomes blocked/stale or recovers
  - Photo coverage drops or many photos expire
  - Verify/Sold/parts count changes materially
  - Sync/upload/live verification failure

- Never claim a source was refreshed if it was blocked/stale.
- Never claim seller was messaged while messaging is paused.
- Never claim no reply if thread could not be checked; say reply unknown.

## 23. Error handling

Handle gracefully:
- Data file missing/corrupt/old
- Source blocked, login expired, rate limited, identity prompt
- Photo expired/broken
- Listing removed/sold/pending
- Duplicate listings
- Invalid date/price/distance/year
- Offline/PWA cache old version
- GitHub Pages deploy lag

User-facing errors must be plain language, with what still works and what Peace should do. Technical details belong in logs/report, not cluttering the app.

## 24. Deployment requirements

- Bump service-worker/cache version on every code change.
- Upload only intended files to `Azka-Motors/vehicle-dashboard`.
- Never overwrite `data/listings.json` during a Muse Facebook sync.
- Verify GitHub commit and file SHA.
- Verify live GitHub Pages serves new code/data; Pages may lag.
- Provide cache-busting link.
- If live cannot be verified, say so plainly.

## 25. Exact task for Copilot/other AI

Paste this with the repository open:

“Read AI_IMPROVEMENT_PROMPT.md completely. Inspect the whole repository and live app. Audit data quality, classification, sorting, filters, counts, photos, listed times, distances, mobile navigation, cache/PWA, privacy, and tests. Fix root causes, not symptoms. Preserve all Peace rules in the prompt. Do not message sellers, bid, buy, or touch other repos. Add regression tests for every bug. Run all tests. Deploy only intended files, bump cache version, verify live GitHub Pages, and give the complete final report in the format required by the prompt. If anything cannot be verified, state it honestly instead of claiming fixed/live/error-free.”
