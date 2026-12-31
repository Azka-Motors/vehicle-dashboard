# Azka Motors · GitHub and Muse handoff

This update belongs exclusively to **Azka-Motors/vehicle-dashboard**. Keep the dealership sales website, mobile phone project and other repositories untouched. The owner wants rapid discovery of whole vehicles. Keep seller messages paused, including automated replies. Never bid, buy, reserve, pay, make offers or contact sellers. No cost or profit estimator.

## Release status

Local v51 update prepared against the December 31 ZIP, commit `2b32f1a2c2e61c4b7ffb7e817a9f7c9d78329780`. No remote changes, live deployment or change to Muse's task were made by the preparer. Read AI_IMPROVEMENT_PROMPT.md with this handoff. Keep the owner's whole part-out vehicle exception and never promote an individual component. The code archive contains only the changed files. Preserve both live data files and newer work.

## Changes since v50

This package includes the v50 changes. Apply it once against the original project after reconciling any intervening changes. Do not layer the older archive on top.

- **Since review** establishes a baseline on the first complete, online load with main results. It keeps a 90-day local history of listing identifiers, status, comparable asking price and public VIN when present. New arrivals, price reductions, leads that move out of Verify, and saved cars that close are grouped by tab. Marking the shown results reviewed does not acknowledge hidden, filtered-out or unpaginated results. Storage is per browser. Clearing site data resets the baseline.
- A different listing ID with a matching complete public VIN is a possible relist. It is a review hint only. Never infer identity from matching city and title. Preserve source names, unique IDs and public VIN when known. Avoid recycling IDs.
- New to this device does not mean newly posted. Newest and time-window filters still require original posting evidence. The update banner checks saved feeds while visible and unlocked. Refresh to see changes. No background push or notification service has been added.
- The search generator now recognizes common Prius misspellings and additional 4Runner phrasing. Extra OfferUp searches cover these terms and some Spanish mechanical descriptions. No new marketplace access was established. Stop on first unsuccessful OfferUp response.
- Local release checks passed 48 Python tests and five Node test files. The app test uses a simulated DOM and a clock aligned to the uploaded feed. It does not verify mobile layout, remote access or ongoing sync.

## For GitHub Copilot or the maintainer

1. Verify the repository name and upstream branch. Start an isolated review branch from the latest main. Compare the files with the base commit before applying the overlay. Merge any intervening code edits. Never replace a more recent sync with the ZIP snapshot. Keep the PIN configuration private.
2. Review the file list below. Check out the matching version of the app and importer together. Search tasks should use the current scripts. Run the tests in the repository root. No marketplace access is required for the tests.

```sh
python3 -m unittest discover -s scripts
python3 -m unittest discover -s tests
node tests/test_sort.js
node tests/test_redesign.js
node tests/test_hunt_v50.js
node tests/test_dashboard.js
node tests/test_worker.js
node --check sw.js
git diff --check
git status --short
```

3. Test in a browser at 390, 430, 768 and 1280 pixels. Check unlock, remember and relock, one-column results, filters, rank, tabs, the last-hour review shortcut, price drops, save/share/hide, show more, photos, offline recovery and the update prompt. Never copy a PIN into the repo, tickets, logs or messages. Do not publish test data.
4. Review the change list before merging. Preserve the existing Pages configuration. Verify the Pages deployment at [the hunting dashboard](https://azka-motors.github.io/vehicle-dashboard/?v=51) against the actual deployed file hashes and worker version. A query string alone does not verify a deployment. Record the commit, deployment status, checks and source timestamps. Report failures.
5. Confirm Muse has the same contract below before scheduling the next importer change. The prior README contains outdated instructions about per-tab sorting and a local GitHub token. The new Refresh button only reloads saved feeds. No token is needed or requested.

## For Muse

- Continue the authorized 30-minute schedule. Use permitted sources only. Stop on identity, login, CAPTCHA or rate-limit warnings. Never bypass them. Record each source attempt, query, raw count, retained count, actual success time and failure reason independently. Do not treat cached search results or mirrors as official confirmations.
- Preserve the complete previous export. Run the updated scripts/sync_facebook.py on a copy first. Pass a snapshot with listings, verifyListings, soldListings, partsExcludedListings, sourceSync and sanitized hotDealAlerts. Missing previous active listings go to Verify during partial updates. Include all currently confirmed rows to prevent accidental demotion. Check counts and unique identities across buckets. Only replace data/facebook.json. Compare the data/listings.json SHA-256 before and after every Muse sync. Fail on mismatches.
- Use verified source posting fields only. Keep firstSeenAt immutable when known. Never substitute fetchedAt, syncedAt or firstSeenAt for postedAt. Preserve public listing links, official auction lots, real photo URLs and expiry metadata. Use consistent source names and ISO timestamps with offsets. Keep personal contact data from private communications out of all public files.
- Send explicit Available or Pending status only with evidence. For non-auctions use Private only with supporting evidence. Leave unproven seller type and availability unknown. These leads remain findable in Verify. The one-hour shortcut includes the most recent verified posting times. Active listings need a source success within 60 minutes. Empty, blocked and stale sources cannot create HOT results.
- Keep year 2006+, known distance within 800 miles of 30168, no Honda Accord, no individual components or finance amounts. Wrecked requires qualifying damage and the specified 2022–2027 models. Keep mirror amounts marked as indexed and preserve priceType. Identify Buy It Now separately from bids.
- HOT requires a non-auction, score at least 85, verified availability and seller, complete vehicle, price at least $1,000, recognizable title status, mileage, usable photo, original posting within 24 hours, recent item check and at least a 20% discount against three or more similar asking prices. Supply sellerVerified, wholeCarVerified and lastCheckedAt only where supported. Do not fabricate evidence to obtain alerts. Part-out scores are currently capped at 40. For a HOT lead provide a draft only. Deduplicate alerts by source, listing and event. No private thread IDs, messages, phone numbers, names or credentials in public alerts. Full reply content stays private.
- The browser checks published snapshots every two minutes while visible and unlocked. This does not change upstream collection frequency. When measuring speed, report posting-to-first-discovery and discovery-to-publication separately. Record unknown times as unknown.

## Changed files

| File | Change |
|---|---|
| index.html | Unified eligibility, exact time windows, review shortcut, persisted filter summary, price drops, source coverage, auction price provenance, explainable score, draft only, normalized ID/VIN search, responsive controls and update banner. Removed the optional workflow dispatch from Refresh. |
| sw.js | v51 cache, scope-limited cleanup, validated network-first feeds and marked offline fallback. |
| scripts/listing_rules.py | Explicit closure states, strict radius boundary, date checks, vehicle-family and damage matching, identity keys and public field cleanup. |
| scripts/search.py | Broader search terms, qualifying wreck classification, sequential OfferUp requests, stop on warning, source status and preservation of existing listings and sold history. |
| scripts/sync_facebook.py | Staged write, protected output path, merge prior states, preserve original discovery and price history, filter alert links and sanitize records. |
| scripts/test_listing_rules.py | Skip artificial wait time in a mocked search test. |
| tests/test_redesign.js | Require v51 in both worker and app. |
| tests/test_dashboard.js | Exercise app logic against both files using a simulated document and snapshot clock. |
| tests/test_hunt_v50.js | Test 76 classification, time, HOT, price, photo and search assertions. |
| tests/test_sync_v50.py | Test partial imports, restoration, price drops, explicit sales, identity collisions, blocked searches, full round trip and output protection. |
| tests/test_worker.js | Simulated fetch tests for corrupt data, offline fallback and cache scope. |
| HUNTING-HANDOFF.md | Shared integration and release instructions. |
| AGENTS.md | Scope and synchronization instructions for coding agents. |

## Remaining work

Browser rendering and interactions, external photo retrieval, present inventory, current platform access, delivery of notifications, synchronized operation with the actual scheduled Muse job, the real Pages cache and deployment all require verification. This release does not install background push notifications or alter the platform search schedule. Public GitHub data remains public even with the app lock. Review older data and history separately for unnecessary identifiers.
