// Redesign regression checks (v49). Run: node tests/test_redesign.js
const fs = require("fs"), assert = require("assert"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
const sw = fs.readFileSync(path.join(__dirname, "..", "sw.js"), "utf8");

// Simple primary navigation, in order, no duplicate category tabs.
const tabsFn = html.split("function displayTabs(){")[1].split("function tabDef")[0];
assert(tabsFn.includes('"prius","4runner","ct200h","lx570"'), "primary model order");
assert(!tabsFn.includes('catByKey("saved")'), "no Saved tab clutter");
assert(html.includes('ct200h:"CT 200h"') && html.includes('lx570:"LX 570"'), "short labels");

// Visible sort dropdown + collapsed filters; sale segmented control kept.
assert(html.includes('<select id="sortSelect"'), "sort dropdown");
assert(html.includes('id="toolsToggle"'), "filters toggle");
assert(html.includes('data-sale="auction"') && html.includes('data-sale="nonauction"'), "sale segmented");
assert(html.includes('$("sortSelect").addEventListener("change"'), "sort handler");

// Clutter sections removed from render path.
assert(!html.includes("Recently checked · posting time unknown"), "no recently-checked section");
assert(!html.includes("Top private-seller high-trim"), "no top3 section");
assert(!html.includes("Best deal right now"), "no hero card tag");
assert(html.includes('id="resultsTitle"') && html.includes('id="resultsMeta"'), "one results heading");

// Uniform card facts.
for (const bit of ["pricerow","scorepill","facts","listedLabel(x)","Open listing"])
  assert(html.includes(bit), "card has " + bit);

// Rules preserved in display layer.
for (const bit of ["MIN_YEAR = 2006","isAccord(x)","isExplicitlySold(x)","isVerify(x)",
                   "partsReason(x)","dealerFinanceReason(x)","RADIUS_MILES"])
  assert(html.includes(bit), "rule kept " + bit);

// Sticky only tab row; large tap targets; back-to-top clear of cards.
assert(/\.tabs\{position:sticky;top:0/.test(html), "sticky tabs");
assert(/\.tools\{position:static/.test(html), "tools not sticky overlay");
assert(html.includes("min-height:48px") && html.includes("min-height:50px"), "tap targets");
assert(html.includes("padding-bottom:88px"), "bottom clearance");

// Cache bump.
assert(sw.includes("vehicle-dashboard-v54"), "sw v54");
assert(html.includes('sw.js?v=54'), "register v54");
assert(html.includes('key:"replies"') && html.includes("hotDealAlerts"), "replies tab");
assert(!html.includes("replyText"), "no private reply text in app");
console.log("test_redesign.js: all assertions passed");

// 2022+ Wrecked tab (v49): before Verify, counted, All includes it via
// main pool, and Lexus luxury never falls into the CT 200h model tab.
assert(html.includes('key:"luxury-wrecked", label:"💥 2022+ Wrecked"'), "wrecked tab label");
assert(tabsFn.indexOf('catByKey("luxury-wrecked")') < tabsFn.indexOf('catByKey("verify")'), "wrecked before verify");
assert(html.includes('"luxury-wrecked": main.filter'), "wrecked count");
assert(html.includes('if (c === "luxury-wrecked") return null;'), "no duplicate model tab");
assert(html.includes('match:x => /ct\\s?200h/.test(txt(x))'), "CT match stays ct200h-only");
assert(html.includes("function auctionWhen(x)"), "auction ET label");
console.log("test_redesign.js: 2022+ Wrecked assertions passed");

// v54 Latest strip + ranking wiring.
for (const bit of ["function latestStripHtml","🆕 Latest listed","Last 1h:","Last 6h:","Last 24h:",
                   "Time not shown by source:","fetched/synced time is never used as listed time",
                   "AzkaHunt.huntAdjust(x,auction,DATA.sourceSync)"])
  assert(html.includes(bit), "v54 latest/ranking " + bit);
console.log("test_redesign.js: v54 assertions passed");
