// Run actual page logic on both feeds. No PIN input or outbound network.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const read=f=>fs.readFileSync(path.join(process.argv[2]||path.resolve(__dirname,'..'),f),'utf8');
const js=read('index.html').split('<script>')[1].split('</script>')[0];
const feed=JSON.parse(read('data/facebook.json'));
let now=Date.parse(feed.generatedAt)+30000;
class Clock extends Date {static now(){return now} constructor(...args){super(...(args.length?args:[now]))}}
const nodes={},saved=new Map(),calls=[],listeners={};
const node=id=>nodes[id]??={id,dataset:{},style:{setProperty(){}},classList:{toggle(){},remove(){},add(){},contains(){return false}},options:[],appendChild(){},after(){},setAttribute(){},getClientRects(){return []},getBoundingClientRect(){return {height:70}},querySelectorAll:()=>[],addEventListener(k,fn){listeners[id+k]=fn},querySelector:()=>null,scrollIntoView(){}};
const doc={...node('document'),getElementById:node,createElement:node,querySelectorAll:()=>[],querySelector:()=>null,documentElement:node('root'),body:node('body')};
const context=vm.createContext({Date:Clock,URL,URLSearchParams,console,Intl,document:doc,localStorage:{getItem:k=>saved.get(k),setItem:(k,v)=>saved.set(k,v)},navigator:{userAgent:'test',onLine:true},location:{href:'https://example.org/'},matchMedia:()=>({matches:false}),addEventListener(){},setInterval(){},setTimeout(){},clearTimeout(){},scrollTo(){},fetch:async p=>{calls.push(p);assert.match(p,/^data\/(listings|facebook)\.json/);return {ok:true,json:()=>JSON.parse(read(p.split('?')[0]))}}});
context.window=context;
const run=s=>vm.runInContext(s,context);
run(js.replace('} catch(e){\n    $("status").textContent =','} catch(e){throw e;\n    $("status").textContent ='));
assert.equal(calls.length,0);
(async()=>{
await run('loadData(false)');
assert.equal(calls.length,0);
node('pinLock').hidden=true;
await run('loadData(false)');
assert.equal(calls.length,2);
console.log(run('[$("status").innerHTML,$("tabs").innerHTML.replace(/<[^>]*>/g,"").replace(/\\s+/g," "),DATA.listings.filter(isHot).length,DATA.listings.filter(x=>!x.listingStatus).length,DATA.listings.filter(x=>x.imageUrl).length]'));
for(const sort of ['newest','distance','priceAsc','bestDeal','priceDesc','yearDesc']){
 run('applySort("'+sort+'")');
 const list=run('visibleListings()');
 if(process.env.REPORT) console.log(sort,JSON.stringify(list.slice(0,10).map(x=>[x.title,x.city,x.state,x.distanceMiles,x.price,x.postedAt,x.url])));
 assert.ok(list.length>0);
}
const check=expr=>assert.ok(run(expr),expr);
check('DATA.listings.every(x=>!isVerify(x)&&!isExplicitlySold(x)&&!isAccord(x)&&!partsReason(x)&&!dealerFinanceReason(x)&&!beforeMinYear(x))');
check('DATA.listings.filter(isAuction).length>0'); // audit: auctions must not be hidden by soft evidence gaps
for(const mins of [60,180,720,1440]){run('activeTab="all";FILTERS={...FILTER_DEFAULTS,minutes:'+mins+'};render()');check('visibleListings().every(x=>recent(x,'+mins+'))');}
run('activeTab="all";FILTERS={...FILTER_DEFAULTS};setSortFor("all","newest");render()');
check('visibleListings().filter(x=>postedTime(x)).length>0 && postedTime(visibleListings()[0])>=postedTime(visibleListings().find(x=>postedTime(x)))');
check('DATA.soldListings.every(isExplicitlySold)');
check('DATA.verifyListings.every(x=>!isHot(x)&&!isExplicitlySold(x))');
check('DATA.soldListings.every(x=>!isHot(x))');
check('DATA.listings.every(x=>!DATA.soldListings.some(y=>y.id===x.id)&&!DATA.verifyListings.some(y=>y.id===x.id))');
check('!hasProblem({damage:"No problem stated in listing text"}) && hasProblem({damage:"Needs hybrid battery"})');
check('partsReason({title:"2015 Prius brake booster for sale"}) && !partsReason({title:"2015 Prius needs brake booster",price:1400})');
check('dealerFinanceReason({title:"2015 Toyota Prius $900 down payment financing",source:"OfferUp"})');
check('dedupeListings([{id:"a",url:"https://example.org/1",vin:"1HGCM82633A004352"},{id:"b",url:"https://example.org/2",vin:"1HGCM82633A004352"}]).length===1');
check('dedupeListings([1,2].map(id=>({id,url:"https://example.org/"+id,title:"2012 Toyota Prius",price:3000,city:"Atlanta"}))).length===2');
check('dedupeListings([{id:"a",source:"IAA",lotNumber:111,url:"https://iaai.com/1"},{id:"b",source:"Copart",lotNumber:111,url:"https://copart.com/lot/111"}]).length===2');
check('isExplicitlySold({listingStatus:"out of stock"}) && !isExplicitlySold({listingStatus:"Not returned"})');
check('auctionDays({auctionDate:easternDay(new Date())})===0');
check('isAccord({title:"2016 Honda Accord"}) && beforeMinYear({year:2005})');
check('AzkaHunt.codeMatch({lotNumber:"839-102"},"839 102")');
check('!postedTime({postedAt:new Date().toISOString(),source:"Facebook",postedAtSource:"syncedAt"})');
check('visibleListings().every(x=>Number.isFinite(x.distanceMiles)&&x.distanceMiles>=0&&x.distanceMiles<=800)');
run('setSortFor("all","newest")');
for(const tab of ['all','model-prius','model-4runner','model-ct200h','model-lx570','luxury-wrecked','sold','verify']){
 run('activeTab='+JSON.stringify(tab)+';render()');
 check('sortFor(activeTab)==="newest"');
 check('visibleListings().length===visibleListings().filter(isAuction).length+visibleListings().filter(x=>!isAuction(x)).length');
 const rows=run('visibleListings().map(x=>({time:postedTime(x),d:x.distanceMiles,p:AzkaHunt.price(x,isAuction(x))}))');
 for(let i=1;i<rows.length;i++){
  const a=rows[i-1],b=rows[i];
  assert.ok((a.time??0)>=(b.time??0));
  if(a.time===b.time)assert.ok((a.d??Infinity)<=(b.d??Infinity));
 }
 run('setSortFor(activeTab,"distance")');
 check('visibleListings().every((x,i,a)=>!i||a[i-1].distanceMiles<x.distanceMiles||(a[i-1].distanceMiles===x.distanceMiles&&postedTime(a[i-1])>=postedTime(x))||x.distanceMiles==null)');
 run('setSortFor(activeTab,"newest")');
}
run('activeTab="all";FILTERS={...FILTER_DEFAULTS,minutes:1440,saleType:"nonauction",q:"prius",photoOnly:true,maxPrice:7500,maxDist:100};render()');
check('visibleListings().every(x=>!isAuction(x)&&x.price<=7500&&x.distanceMiles<=100&&recent(x,1440)&&AzkaHunt.photo(x))');
check('activeFilterCount()===6');
run('FILTERS.hotOnly=true;render()');
check('visibleListings().every(isHot)');
run('FILTERS={...FILTER_DEFAULTS};activeTab="all";render()');
const urgent=run('$("urgent").textContent');
run('$("urgent").onclick()');
check('activeTab==="verify" && FILTERS.minutes===60 && visibleListings().every(x=>recent(x,60))');
console.log('Recent review',urgent,run('visibleListings().length'));
run('activeTab="all"; FILTERS={...FILTER_DEFAULTS};window.__vdLimit=108;applySort("priceAsc")');
check('window.__vdLimit===36');
check('visibleListings().every((x,i,a)=>{const p=AzkaHunt.price(x,isAuction(x)),q=i?AzkaHunt.price(a[i-1],isAuction(a[i-1])):null;return !i||p==null||q==null||p>=q})');
if(process.env.REPORT) console.log('METRICS',JSON.stringify(run(`({sources:coverageRows().map(c=>[c.source,plainCoverage(c).pill,plainCoverage(c).note]),counts:[DATA.listings.length,DATA.verifyListings.length,DATA.soldListings.length,DATA.listings.filter(isAuction).length,DATA.listings.filter(x=>recent(x,1440)).length,DATA.listings.filter(x=>postedTime(x)).length,DATA.listings.filter(x=>x.listingStatus==='Pending').length,DATA.listings.filter(x=>x.imageExpiresAt).length],reasons:DATA.verifyListings.reduce((acc,x)=>{let k=x.verifyReason;acc[k]=(acc[k]||0)+1;return acc},{})})`)));
check('!Discovery.all(DATA).some(x=>x.huntChange)');
check('normalizeModel("2015 PrUis")==="2015 prius" && normalizeModel("four-runner")==="4runner"');
run(`
 const example={...DATA.listings[0],id:"demo",price:4100,vin:"5YJSA1E26JF123456",postedAt:null,postedAtSource:null};
 const demo={listings:[example],sourceSync:DATA.sourceSync};
 Discovery.compare(demo);
`);
check('example.huntChange==="New to this device" && !postedTime(example)');
run('Discovery.remember(demo); Discovery.compare(demo)');
check('!example.huntChange');
run('example.price=3500;store.saved=new Set(["demo"]);Discovery.compare(demo)');
check('example.huntChange==="Saved · Price down $600"');
run('demo.partial=true; Discovery.compare(demo)');
check('!example.huntChange');
run('demo.partial=false;example.id="demo-relist"; Discovery.compare(demo)');
check('example.huntChange==="Possible relist · same VIN"');
run('example.id="demo";example.sold=true;Discovery.compare(demo)');
check('example.huntChange==="Saved listing closed"');
run('example.sold=false;demo.offline=true;Discovery.compare(demo)');
check('!example.huntChange');
run('demo.offline=false; Discovery.compare(demo); Discovery.remember(demo); Discovery.compare(demo)');
check('!example.huntChange');
run('example.verify=true; Discovery.remember(demo); example.verify=false;Discovery.compare(demo)');
check('example.huntChange==="Now in main results"');
run('example.price=3000; Discovery.compare(demo); const second={...example,id:"second",vin:null}; demo.listings.push(second); Discovery.compare(demo); Discovery.remember(demo,[example]); Discovery.compare(demo)');
check('!example.huntChange && second.huntChange==="New to this device"');
// Peace screenshot 2026-12-31: persisted Prius v chip hid 291/311 Prius.
run('activeTab="model-prius";FILTERS={...FILTER_DEFAULTS};setSortFor(activeTab,"newest");setModelFilter("prius","v");render()');
check('visibleListings().length<DATA.listings.filter(x=>modelOf(x)==="prius").length');
check('activeFilterCount()===1 && $("resultsTitle").textContent==="Prius v"');
check('$("resultsMeta").textContent.includes("filter on")');
assert.ok(!saved.has("vd-model-filter"));
run('setModelFilter("prius","all");render()');
check('visibleListings().length===DATA.listings.filter(x=>modelOf(x)==="prius"&&!store.hidden.has(x.id)).length');
check('activeFilterCount()===0 && $("resultsTitle").textContent==="Prius"');
check('postedTime(visibleListings()[0])===Math.max(...visibleListings().map(x=>postedTime(x)||0))');
console.log('Prius newest',run('visibleListings().length'),run('visibleListings()[0].title'),run('visibleListings()[0].postedAt'));
now+=7200000;
await run('loadData(false)');
check('!DATA.listings.some(isHot) && DATA.verifyListings.length>0');
console.log('dashboard checks passed');
})().catch(e=>{console.error(e);process.exitCode=1});
