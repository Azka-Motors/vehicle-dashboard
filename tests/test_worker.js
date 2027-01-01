const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict"),path=require("node:path");
const listeners={},stores=new Map(),scope="https://example.test/vehicle-dashboard/";
let mode="network",wait;
const caches={
  async open(k){if(!stores.has(k))stores.set(k,new Map()); const m=stores.get(k);return {
    put:async(k,v)=>m.set(k,v.clone()),match:async k=>m.get(k)?.clone(),addAll:async()=>{}
  }},
  keys:async()=>[...stores.keys()],delete:async k=>stores.delete(k)
};
const self={registration:{scope},addEventListener:(k,f)=>listeners[k]=f,clients:{claim:async()=>{}},skipWaiting:async()=>{}};
vm.runInNewContext(fs.readFileSync(path.resolve(__dirname,'../sw.js'),'utf8'),{self,caches,URL,Request,Response,AbortController,setTimeout,clearTimeout,
  fetch:async()=>{if(mode==='offline')throw Error('offline');
    return new Response(mode==='bad'?'{}':JSON.stringify({generatedAt:new Date().toISOString(),listings:[]}));}
});
function get(url){
 let promise;
 listeners.fetch({request:new Request(url),respondWith:p=>promise=p});
 return promise;
}
(async()=>{
 await caches.open("unrelated");
 await caches.open("vehicle-dashboard-v49");
 listeners.activate({waitUntil:p=>wait=p}); await wait;
 assert(stores.has("unrelated")); assert(!stores.has("vehicle-dashboard-v49"));
 assert.equal(get('https://example.test/other/data/facebook.json'),undefined);
 for(const f of ['facebook','listings']){
  const url=scope+'data/'+f+'.json';
  mode="network";assert.ok((await get(url+'?t=1')).ok);
  for(mode of ['offline','bad']){
    const r=await get(url+'?t=2');
    assert.equal(r.headers.get('X-Azka-Offline'),'1');
    assert.deepEqual((await r.json()).listings,[]);
  }
 }
 console.log("Worker fallback, validation and scope checks passed");
})().catch(e=>{console.error(e);process.exitCode=1});
