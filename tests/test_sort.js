// Sort logic tests: extracts SORT-LOGIC block from index.html.
// Run: node tests/test_sort.js
const fs = require("fs"), assert = require("assert"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
let block = html.split("/* SORT-LOGIC-START")[1].split("/* SORT-LOGIC-END */")[0];
block = block.slice(block.indexOf("*/") + 2); // drop marker comment body
assert(block && block.includes("function sortRows"), "sort block found");
// Stubs for browser/page dependencies + blocked localStorage (the
// "clicking Newest first still nothing" failure mode).
const RADIUS_MILES = 800;
const localStorage = { getItem(){ throw new Error("blocked"); },
                       setItem(){ throw new Error("blocked"); } };
function postedTime(x){
  if (!x.postedAt || !x.postedAtSource) return null;
  const t = Date.parse(x.postedAt);
  return isNaN(t) || t > Date.now() ? null : t;
}
const safeUrl = u => /^https?:\/\//.test(String(u || "")) ? u : null;
const dealScore = x => x._score || 0;
const SORTS = [
  {key:"newest"},{key:"bestDeal"},{key:"distance"},{key:"nearNew"},
  {key:"priceAsc"},{key:"priceDesc"},{key:"profit"},{key:"yearDesc"}];
eval(block);

const now = Date.now(), iso = ms => new Date(now - ms).toISOString();
const rows = [
  {id:"old",  postedAt:iso(5*864e5), postedAtSource:"fb", price:3000, distanceMiles:50,  year:2012, _score:90},
  {id:"new",  postedAt:iso(36e5),    postedAtSource:"fb", price:9000, distanceMiles:400, year:2018, _score:40, imageUrl:"https://x/y.jpg"},
  {id:"mid",  postedAt:iso(864e5),   postedAtSource:"fb", price:5000, distanceMiles:10,  year:2015, _score:60},
  {id:"none", postedAt:null,         postedAtSource:null, price:1000, distanceMiles:5,   year:2020, _score:99},
  {id:"noprice", postedAt:iso(72e5), postedAtSource:"fb", price:null, distanceMiles:null,year:null, _score:10},
];
const ids = r => r.map(x => x.id);
// Newest first: verified postedAt desc, null-time last.
assert.deepStrictEqual(ids(sortRows(rows,"newest")), ["new","noprice","mid","old","none"]);
// Best deals + price sorts still work, unknowns last.
assert.deepStrictEqual(ids(sortRows(rows,"bestDeal")), ["none","old","mid","new","noprice"]);
assert.deepStrictEqual(ids(sortRows(rows,"priceAsc")), ["none","old","mid","new","noprice"]);
assert.deepStrictEqual(ids(sortRows(rows,"priceDesc")), ["new","mid","old","none","noprice"]);
assert.deepStrictEqual(ids(sortRows(rows,"distance")), ["none","mid","old","new","noprice"]);
assert.deepStrictEqual(ids(sortRows(rows,"yearDesc")), ["none","new","mid","old","noprice"]);
// User choice sticks in memory even with localStorage blocked, and
// is not forced back to Best deals.
assert.strictEqual(sortFor("all"), "bestDeal");
setSortFor("all", "newest");
assert.strictEqual(sortFor("all"), "newest");
assert.strictEqual(sortFor("model-prius"), "newest"); // one global sort, every tab
setSortFor("all", "bogus");
assert.strictEqual(sortFor("all"), "newest");
// Input array not mutated.
assert.strictEqual(rows[0].id, "old");
console.log("test_sort.js: all assertions passed");
