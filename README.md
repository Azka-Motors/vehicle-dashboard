# Vehicles Search Dashboard — standalone (works without Muse)

This is Pashtunzai's own copy of the Vehicles Search Dashboard. Once it is hosted
(free, on GitHub Pages), it keeps looking for his cars every 30 minutes by
itself, and he opens it from an icon on his phone home screen. Muse is not
needed for it to run.

**What it looks for**

- Prius (all variants: Prius, Prius c, Prius v, Prius Prime) 2010–2016 —
  accident / problem / salvage / no title, guidance $3,000 or less
- Prius 2017–2026 — accident / problem / salvage / no title,
  guidance $8,000 or less (2016 and up)
- 2017+ high-trim Prius only (Prime Advanced/Limited/XLE/XSE,
  Prius Four/Four Touring/XLE/Limited), private sellers only,
  ranked by profit score; asking prices only, no suggested offers
- Toyota 4Runner 2006 and up — V6 4x4 only; if the listing does not prove
  4x4 it is labeled **UNCONFIRMED**
- Lexus LX 570 2010 and up — accident cars only
- Lexus CT 200h 2010 and up (US model years 2011–2017) — any condition,
  problem cars especially wanted, guidance $4,500 or less
- Base: ZIP 30168 (Austell, GA). Strict 800-mile limit for every
  category; unknown-distance and over-800-mile listings are excluded.

**Private sellers and auctions only.** Dealer listings, dealer-like
repeat sellers (same seller id/profile/name/phone on 3+ distinct cars),
dealer/doc fees, and finance / down-payment / monthly-payment /
enganche / inicial listings are excluded in the automatic search, in
the Muse sync, and again on the page itself — so dealer cars already
sitting in an older data file disappear when the updated page loads.
Craigslist is searched owner-only, Cars.com private-seller-only, and
the dealer-only TrueCar probe is not run. Unlabelled listings from
dealer-heavy marketplaces (Cars.com, Autotrader, CarGurus, TrueCar)
are kept only with explicit private/owner proof. A private seller
saying "not a dealer, no dealer fees, cash only no financing" is kept.

It never messages a seller and never bids on anything. Pashtunzai always
decides and pays himself.

---

## Setup (one time, about 15 minutes)

You need a free GitHub account. Nothing here costs money.

### 1. Create the GitHub account and repository

1. Go to <https://github.com> and click **Sign up**. Use your email
   (for example `Pashtunzai25@gmail.com`), pick a username and password,
   and verify the email GitHub sends you.
2. Click the **+** at the top right → **New repository**.
3. Name it `vehicle-dashboard`. Choose **Public**
   (GitHub Pages is free for public repositories).
4. Do **not** tick "Add a README" — the files already include one.
5. Click **Create repository**.

### 2. Upload these files

1. On the new repository page, click **uploading an existing file**
   (or **Add file → Upload files**).
2. Drag in **everything inside this folder** — `index.html`,
   `manifest.webmanifest`, `sw.js`, `README.md`, and the `data`,
   `scripts`, `icons`, and `.github` folders.
   - Important: the `.github` folder must upload too, because it contains
     the automatic search. If your computer hides folders starting with a
     dot, use GitHub Desktop or `git` instead (see "Uploading with git"
     below), which always includes it.
3. Click **Commit changes**.

### 3. Turn on the automatic search (GitHub Actions)

1. Open the **Actions** tab of the repository.
2. If GitHub asks, click **I understand my workflows, enable them**.
3. Click **Search cars** on the left, then **Run workflow** →
   **Run workflow** to do the first search right away.
4. After that it runs **by itself every 30 minutes**, day and night,
   and saves fresh cars into `data/listings.json`. You do not need to
   keep any computer or phone on.
   - Note: GitHub sometimes delays scheduled runs by a few minutes,
     and it pauses schedules in repositories with no activity for
     60 days. The search commits a file whenever results change, which
     normally counts as activity. If it ever pauses, open the Actions
     tab and click **Enable workflow**.

### 4. Turn on the website (GitHub Pages)

1. Open **Settings** → **Pages** (left sidebar).
2. Under "Build and deployment", Source: **Deploy from a branch**.
3. Branch: **main**, folder: **/ (root)**. Click **Save**.
4. Wait 1–2 minutes, refresh the page, and GitHub shows your address,
   like `https://YOUR-USERNAME.github.io/vehicle-dashboard/`.
   That is your dashboard. It is yours — it does not use Muse at all.

### 5. Put it on your phone home screen

**iPhone (Safari):**

1. Open your dashboard address in **Safari** (must be Safari, not Chrome).
2. Tap the **Share** button (square with an arrow).
3. Tap **Add to Home Screen**, name it `Cars`, tap **Add**.
4. You now have a green car icon. Tap it any time — it opens full-screen
   like an app, with the big **Search Cars Now** button on top.

**Mac (Safari or Chrome):**

1. Open the dashboard address in Safari → **File → Add to Dock**, or in
   Chrome click the install icon in the address bar.
2. It then lives in your Dock like an app. Repeat on each Mac.

**Android (Chrome):**

1. Open the dashboard address in Chrome.
2. Tap the **⋮** menu → **Add to Home screen** (or **Install app**).
3. Tap **Add**.

### 6. Using it

- **Search Cars Now** loads the newest saved results instantly.
  The automatic search refreshes them every 30 minutes.
- **One tab per model, near the front:** All cars, **Prius — All**,
  **4Runner — All**, **LX 570 — All** and **Lexus CT 200h — All**
  (2010 and up; US model years are 2011–2017, shown even when it has
  0 cars), plus a tab for any other model found in the data
  (Corolla, GX460, Tesla, …). Inside a model tab, optional chips
  narrow it — for Prius: All Prius / 2010–2016 / 2017–2026 /
  High-trim / Prius v / Prius c / Prime — or leave it on All to see
  every one of that model, newest first. The existing separate tabs
  (Prius 2010–2016, Prius 2017–2026, high-trim Prius, 4Runner,
  LX 570) and Saved cars are still there too.
- **♡ Save** and **Hide** are remembered on that phone only.
- **Latest listings first:** every section opens sorted **🆕 Newest
  first** (a one-time reset replaces any older remembered sort, then
  your future choices are remembered per section). A **🆕 Latest cars**
  strip at the top shows the newest 5 listings in the tab you are
  viewing (on the LX 570 tab, only LX 570s) across all sources with
  how long ago each was originally posted when the source verifies it, and fresh cars get a big
  green **NEW** badge and outline. Future auction dates never count
  as a listing date.
- On iPhone the sticky bar stays slim while you scroll: compact
  model tabs, the Auction / Non-auction toggle, and one
  **⇅ Sort · ⚙ Filters** button. Sort, search and all filters open
  in a panel over the cars (they never push the cars down), and the
  bar slims further once you start scrolling, so the cars get
  almost the whole screen. On Mac/desktop the same idea applies:
  a compact one-line header with Search on the right, a slim sticky
  bar (tabs, model chips, Auction toggle, one Sort · Filters button
  opening an overlay panel), a one-row Latest strip, and a wider,
  denser card grid — so many more cars are visible on the first
  screen and while scrolling.
  Sort (newest / distance / price / profit / year) is remembered per
  section; the search text and all filters are remembered on that
  device too.
- **Auction or non-auction:** prominent **All vehicles** /
  **🏷 Auction only** (Copart, IAA, SCA, AutoBidMaster, A Better Bid,
  RideSafely, or any listing with an auction flag/date) /
  **🤝 Non-auction only** (Facebook Marketplace, OfferUp, Craigslist
  owner listings and other private sellers — never dealers or finance
  listings) buttons with counts for the current tab.
  The choice works inside every model tab together with the smart
  filters and is remembered on that device. Copart/IAA cards open the
  actual bidding site (`copart.com/lot/<lot>`,
  `iaai.com/VehicleDetail/<stock>~US`); any salvage-mirror page is
  kept only as a secondary **Mirror details** link.
- **Smart filters:** one-tap chips for **📞 Has phone**,
  **🏷 Auction ending ≤3 days**, Saved only, With photo and Within
  price guidance, plus **⚙ More filters** for source
  (Facebook / Copart / IAA / OfferUp / other), title
  (clean / salvage / rebuilt / no title / unknown), max-price and
  max-distance sliders, a "Showing X of Y" count, and
  **Clear all filters**. A set max price/distance hides cars whose
  price/distance is not stated.
- **Badges** call out 🆕 NEW cars (verified original posting time within the last day),
  ↓ price drops (compared with the price this device saw before),
  📞 Has phone, and auction countdowns (Today / tomorrow / in Xd).
- Every card has big one-tap actions: **Open ad**, **📞 Call**
  (when a number is posted), **♡ Save**, **↗ Share**,
  **⧉ Copy link** and **Hide**. A ↑ button jumps back to the top.
  Asking prices only — the app never suggests an offer price.
- **👆 Tap to search yourself:** websites that block automatic search
  (Craigslist owner-only Atlanta + Florida, eBay Motors, Copart, IAA,
  Cars.com private sellers, Autotrader, CarGurus) and Facebook each get
  one-tap buttons that open
  the site already searched for the tab you picked — car type, year
  range, price limit and ZIP 30168 area filled in, newest
  first where the site allows it.
- "Which websites were checked?" uses plain colors: **🟢 green** =
  searched automatically for you (OfferUp), **🟡 yellow** = tap a
  button to search yourself.
- The best car gets a **🏆 Best deal right now** hero card; every card
  shows price first with title, distance and profit badges. The page
  shows last-search and next-search times, and an install hint on
  iPhone/Mac until it is added as an app.

---

## Honest limitations (read this)

- **Facebook Marketplace is manual.** It needs your logged-in account, so
  this dashboard does **not** scrape it and never uses your password or
  cookies. Instead you get one-tap Facebook search buttons, newest first.
  This is the biggest difference from the Muse dashboard, which can read
  Marketplace through your connected account.
- **Some sites block automated searches.** Tested on 2026-12-18 from the
  build machine:
  - ✅ **OfferUp** — returned real listings (161 raw across 16 searches).
    Its location follows the search computer's internet address, so
    results are filtered by the city/state printed on each listing;
    unknown-distance cars and cars outside 800 miles of ZIP 30168 are dropped.
  - 🟡 **Craigslist**, **eBay Motors**, **Cars.com**, **CarGurus**,
    **Copart**, **IAA**, **Autotrader** — these sites block automatic
    search, so the dashboard gives one-tap pre-searched buttons for
    each of them instead (per category, with price limits).
  - The script still tries them every run (politely, and it stops early
    when blocked), because blocking can change, and the dashboard shows
    the true status each time. It never solves captchas, never logs in,
    and never invents a listing to fill the page. An empty tab means
    "nothing real matched", not "search didn't run".
- Because of the blocking above, the standalone dashboard will usually
  show **fewer cars** than the Muse dashboard. Its value is that it is
  yours and keeps running even if you cannot use Muse.
- Prices, titles, mileage and damage are copied from the listing text.
  A seller can lie. Always verify title, VIN, and (for 4Runners) that it
  is really V6 4x4 before traveling or paying.
- The profit score is a simple estimate from price vs.
  guidance, year, mileage, title risk and distance — a sorting helper,
  not a guarantee.
- GitHub Pages sites are public: anyone with the link can see the
  dashboard and the listings file. No passwords, tokens, or private
  information are in these files. Do not add any.

## Optional: make the Search button start a fresh search immediately

Normally the button loads the latest results from the every-30-minutes
search. If you later want the button to also *start* a new search run:

1. On GitHub: profile photo → **Settings** → **Developer settings** →
   **Personal access tokens** → **Fine-grained tokens** → **Generate**.
   Limit it to only the `vehicle-dashboard` repository, with
   **Actions: Read and write** permission, and an expiry date.
2. On your phone, open the dashboard, and in the browser console or a
   future settings field save two values in the page's local storage:
   `vd-gh-token` (the token) and `vd-gh-repo`
   (for example `your-username/vehicle-dashboard`).
   The token stays in your phone browser only — it is **not** in the
   code and must never be committed to the repository.
3. Then **Search Cars Now** also triggers the `search.yml` workflow;
   fresh cars appear about 2 minutes later.

This is optional. Skip it if it sounds complicated — the scheduled
search already keeps the dashboard fresh.

## Uploading with git (alternative to drag-and-drop)

```bash
cd standalone-vehicle-dashboard
git init
git add .
git commit -m "Vehicle Dashboard"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/vehicle-dashboard.git
git push -u origin main
```

## Files in this package

| File | What it does |
|---|---|
| `index.html` | The dashboard page (tabs, cards, Search button) |
| `manifest.webmanifest` | Lets the phone install it as an app |
| `sw.js` | Service worker: fast opening, last cars available offline |
| `icons/icon-192.png`, `icons/icon-512.png` | Home-screen icon |
| `data/listings.json` | Latest search results the page reads |
| `scripts/search.py` | The search (Python standard library only) |
| `.github/workflows/search.yml` | Runs the search every 30 minutes |
| `README.md` | This file |

## Run the search yourself (optional, on a computer)

```bash
python3 scripts/search.py
```

It prints which sources answered and rewrites `data/listings.json`.
No installs needed — Python 3 only. To preview the page locally:

```bash
python3 -m http.server 8000
# then open http://localhost:8000
```

## Muse sync (Facebook, Copart, IAA + all sources)
`data/facebook.json` holds cars synced from the Muse Vehicle Dashboard from
every source it checks — Facebook Marketplace, Copart, IAA, Craigslist,
OfferUp, eBay Motors, Cars.com, Autotrader, CarGurus and more — including
seller phone numbers when posted in the ad (shown as tap-to-call), photos,
and auction lot numbers/dates for Copart/IAA. The page merges it with the automatic
`data/listings.json` results; if the file is missing the page still works.
Regenerate it with:
`python3 scripts/sync_facebook.py <listlistings-output.json> data/facebook.json`
then upload `data/facebook.json`. No Facebook login is stored anywhere.

## Listing timestamps

`postedAt` is the seller/lot original posting time in ISO-8601 UTC,
only when verified from the exact source field named in
`postedAtSource` (for example Facebook Marketplace
`listing_created_at.utc`). If the source does not provide a verifiable
posting time, `postedAt` and `postedAtSource` are `null`. OfferUp's
public search feed provides no posting-time field, and a detail page's
"Last updated" is not original posting time, so those rows remain null
unless a verified OfferUp `postDate` is captured. `fetchedAt` and
`syncedAt` are separate and never determine newest-first order or NEW.
`auctionDate` is the sale date, never `postedAt`. Relative posting ages,
when available, are kept separately as approximate with an observed-at
time. The legacy `listedAt` alias, when present, equals `postedAt` only.
Listings are removed from active results only when a source explicitly
marks them sold; a missing or temporarily unavailable ad is not assumed sold.
The Latest section keeps verified posting ages separate from recent source
check times, which are labeled as checks and never presented as ad ages.

The dashboard rejects Muse exports older than two hours rather than presenting
stale Facebook, Copart, IAA or other Muse listings as fresh. The stale feed is
hidden while the automatic OfferUp/public search continues, and the status bar
shows that the Muse sync is stale or unavailable.

## Deep QA notes (2026-12-18)

- Coverage is honest: a source shows **🟢 Automatic (synced from Muse)**
  only when synced cars from it are actually on the page, **🟢 Automatic**
  when this app searched it itself, and **🟡 Tap to search** when the site
  blocks the app's robot and no cars from it are synced yet. Automatic
  status is never faked for Craigslist/Autotrader/etc.
- Every model tab shows only its model; the Latest strip is scoped to the
  tab being viewed. Newest first is the default sort in every section.
- Price amounts are always shown even when a feed labels a car only
  "Buy It Now"; phone numbers are normalized (no doubled +1); only
  http(s) ad/photo links render. Hidden cars can be brought back with
  **Unhide all hidden cars** in More filters.

## PIN lock (5-digit code)

Opening the page asks for a 5-digit PIN. Whoever knows the code can open
it; ticking **Remember this device** (on by default) means that phone/Mac
is not asked again until the PIN changes. Wrong codes are denied, and
5 wrong tries pause unlocking for 30 seconds. **Lock now** in the
🔐 PIN lock section forgets the device and shows the lock screen again.

The plain PIN is never in the code — only its SHA-256 hash is, as
`PIN_HASH` near the top of the script in `index.html`:

```
PIN_HASH = sha256("azka-vehicle-dashboard-pin-v1:" + PIN)
```

To change the shared PIN for every device: use **Change PIN** in the
🔐 PIN lock section (current PIN + new PIN twice). The new PIN works on
that device immediately, and the page shows the new hash — put that hash
in `PIN_HASH` in `index.html` and publish, so every device uses the same
code. Or compute a hash yourself:

```bash
python3 -c "import hashlib,sys;print(hashlib.sha256(('azka-vehicle-dashboard-pin-v1:'+sys.argv[1]).encode()).hexdigest())" <PIN>
```

**Honest limit:** this is a convenience lock, not real security. The
GitHub repo and the `data/listings.json` / `data/facebook.json` files are
public, so anyone can read the car data directly, view the page source,
or bypass the lock screen. A 5-digit code is also easy to guess/brute
force. It keeps casual visitors who only have the link from opening the
page. Making the data truly private would need private hosting with
real sign-in (for example Cloudflare Access or a private server), which
the free public GitHub Pages setup does not provide.

## Theme

Clean, professional automotive theme that follows the device automatically:
light on a Mac/iPhone in light mode, calm dark in dark mode. Strong price/title
hierarchy, clear badges and buttons, soft shadows, visible keyboard focus, and
reduced-motion support. Compact Mac/iPhone layout and the PIN lock are unchanged.
