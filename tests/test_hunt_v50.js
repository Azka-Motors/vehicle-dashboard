const H=require('node:vm').runInNewContext(require('node:fs').readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8').split('<script>')[1].split('if (typeof module')[0]+';AzkaHunt');
const a=require('node:assert/strict');
const t=Date.parse('2026-12-31T21:55:18Z'), iso=d=>new Date(t+d).toISOString();
const sourceName='Facebook Marketplace';
const feeds={[sourceName]:{status:'checked',lastSuccessfulSync:iso(-60000)}};
const car={sourceName,id:'FB-100',title:'2015 Toyota Prius needs brake booster',price:3900,year:2015,mileage:152000,titleStatus:'Clean title',sellerType:'Private',listingStatus:'Available',imageUrl:'https://example.org/p',distanceMiles:800,postedAt:iso(-900000),postedAtSource:'Facebook Marketplace listing_created_at.utc',fetchedAt:iso(-60000),valueVerified:true,wholeCarVerified:true,sellerVerified:true};
let cases=0;
function same(actual,expected){a.equal(actual,expected);cases++}
function hot(p={},points=90){return H.hot({...car,...p},false,feeds,points,t)}
same(H.reason(car,false,feeds,t),'');
same(hot(),true);
same(hot({},84),false);
for(const p of [{verify:true},{sold:true},{listingStatus:'Pending'},{listingStatus:'Sold'},{listingStatus:null},{listingStatus:'Unknown'},{sellerType:'Dealer'},{sellerType:'Private — unverified'},{sellerVerified:false},{distanceMiles:-1},{distanceMiles:801},{distanceMiles:null},{distanceMiles:''},{distanceMiles:NaN},{year:2005},{year:null},{price:1},{price:500},{price:501},{price:999},{price:1234},{price:12345},{price:null},{priceLabel:'Down payment'},{priceLabel:'Monthly'},{imageExpiresAt:iso(-1)},{photoStatus:'expired'},{imageUrl:null},{title:'2010 Prius part out'},{titleStatus:'Not stated'},{postedAtSource:'syncedAt'},{postedAt:iso(1)},{postedAt:iso(-86400001)},{fetchedAt:iso(-3600001)},{mileage:null},{wholeCarVerified:false},{valueVerified:false}])same(hot(p),false);
same(H.hot(car,true,feeds,99,t),false);
for (const status of ['stale','blocked','empty','manual']) same(H.hot(car,false,{[sourceName]:{...feeds[sourceName],status}},99,t),false);
same(H.fresh(car,{},t),false);
same(H.time(car,t),t-900000);
for(const postedAt of ['2026-02-30T11:00:00Z','2026-01-01','bad','2026-01-01T01:00:00'])same(H.time({...car,postedAt},t),null);
for(const postedAtSource of ['fetchedAt','postDate','sync listing_created_at.utc','createdAt',''])same(H.time({...car,postedAtSource},t),null);
same(H.time({...car,sourceName:'OfferUp',postedAtSource:'OfferUp postDate'},t),t-900000);
same(H.photo({...car,photoStatus:'sample'},t),null);
same(H.photo({...car,imageExpiresAt:iso(2000)},t),car.imageUrl);
same(H.codeMatch(car,'fb 100'),true);
same(H.codeMatch({vin:'1A2B3C'},'1A-2B 3C'),true);
same(H.codeMatch({lotNumber:'123456'},'123-456'),true);
same(H.codeMatch(car,'--'),false);
for(const priceLabel of ['Index bid at crawl','Mirror current bid','Indexed highest bid']){
  same(H.price({...car,priceLabel},true),null);
  same(H.auctionLabel({...car,priceLabel}).startsWith('Mirror/indexed'),true);
}
same(H.auctionLabel({...car,priceLabel:'Buy It Now $3,900; current bid $0'}).startsWith('Buy It Now'),true);
same(H.auctionLabel({...car,priceLabel:'No current bid/Buy It Now'}).includes('unverified'),true);
same(H.auctionLabel({...car,priceLabel:'Current bid'}).startsWith('Recorded bid'),true);
same(H.price({...car,priceLabel:'unknown'},true),null);
const wreck={...car,year:2024,category:'luxury-wrecked',title:'2024 Lexus TX',damage:'No damage'};
same(H.reason(wreck,false,feeds,t),'Check damage');
same(H.reason({...wreck,damage:'front end collision'},false,feeds,t),'');
same(H.reason({...wreck,year:2021},false,feeds,t),'Check wrecked model/year');
console.log(cases+' assertions passed');

// v55 hunt ranking: fresh verified beats old/stale/unknown/no-price.
const freshAdj=H.huntAdjust(car,false,feeds,t);
a.ok(freshAdj.points>=8 && freshAdj.cap===100,'fresh verified bonus, no cap');
const oldAdj=H.huntAdjust({...car,postedAt:iso(-40*86400000)},false,feeds,t);
a.ok(oldAdj.points<=-28 && oldAdj.cap<=45,'old listing penalised and capped');
const unknownAdj=H.huntAdjust({...car,postedAt:null,postedAtSource:null},false,feeds,t);
a.ok(unknownAdj.points<=-14 && unknownAdj.cap<=62,'unknown listed time penalised and capped');
const staleFeeds={[sourceName]:{status:'stale',lastSuccessfulSync:iso(-3*86400000)}};
const staleAdj=H.huntAdjust({...car,postedAt:null,postedAtSource:null},false,staleFeeds,t);
a.ok(staleAdj.cap<=50,'unknown time + stale source capped at 50');
const noPriceAdj=H.huntAdjust({...car,price:null},false,feeds,t);
a.ok(noPriceAdj.cap<=35,'price-null capped low');
const bidAdj=H.huntAdjust({...car,priceLabel:'Current bid'},true,feeds,t);
a.ok(bidAdj.cap<=58,'auction bid provisional cap');
const buyNowAdj=H.huntAdjust({...car,priceLabel:'Buy It Now'},true,feeds,t);
a.ok(buyNowAdj.cap===78,'auction Buy Now cap above bid, below verified private');
const mirrorAdj=H.huntAdjust({...car,priceLabel:'Mirror current bid',mirrorUrl:'https://example.org/m'},true,feeds,t);
a.ok(mirrorAdj.cap<=50,'mirror auction capped');
console.log('v55 huntAdjust assertions passed');

// v56 regression: stored profitScore must never drive Best deals/profit sort.
const html56=require('node:fs').readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
a.ok(!/desc\(num\([ab]\.profitScore\)/.test(html56),'profit sort must not use stored profitScore');
a.ok(/profit: \(a,b\) => desc\(dealScore\(a\), dealScore\(b\)\)/.test(html56),'profit sort uses live dealScore');
const inflated={...car,profitScore:92,postedAt:null,postedAtSource:null,sourceName:'OfferUp'};
a.ok(H.huntAdjust(inflated,false,{'OfferUp':{status:'stale',lastSuccessfulSync:iso(-3*86400000)}},t).cap<=50,'stale/time-not-shown inflated profitScore capped');
a.ok(H.huntAdjust({...car,profitScore:89,price:null},false,feeds,t).cap<=35,'price-null inflated profitScore capped');
console.log('v56 stored-profitScore regression assertions passed');
