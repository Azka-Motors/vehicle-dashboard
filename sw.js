// Only this hunting dashboard owns these keys. Never delete sibling app caches.
const CACHE = "vehicle-dashboard-v54";
const SHELL = ["./","./index.html","./manifest.webmanifest","./icons/icon-192.png","./icons/icon-512.png"];
const ROOT = self.registration.scope;
const feeds = new Set(["data/listings.json","data/facebook.json"].map(p=>new URL(p,ROOT).href));
const pages = new Set(SHELL.map(p=>new URL(p,ROOT).href));
self.addEventListener("install",event=>event.waitUntil((async()=>{
  const cache=await caches.open(CACHE);
  await Promise.allSettled([...pages].map(async url=>{
    const r=await fetch(new Request(url,{cache:"reload"}));
    if(r.ok) await cache.put(url,r);
  }));
  await self.skipWaiting();
})()));
self.addEventListener("message",event=>{
  if(event.data?.type==="SKIP_WAITING") event.waitUntil(self.skipWaiting());
});
self.addEventListener("activate",event=>event.waitUntil((async()=>{
  const current=await caches.open(CACHE);
  for(const key of await caches.keys()){
    if(!/^vehicle-dashboard-v[0-9]+$/.test(key)||key===CACHE) continue;
    const previous=await caches.open(key);
    for(const url of feeds){
      const saved=await previous.match(url);
      if(saved && !await current.match(url)) await current.put(url,saved);
    }
    await caches.delete(key);
  }
  await self.clients.claim();
})()));
async function networkFirst(request,key){
  const cache=await caches.open(CACHE);
  try{
    const ctl=new AbortController(); const timer=setTimeout(()=>ctl.abort(),8000);
    let response; try{ response=await fetch(request,{cache:"no-store",signal:ctl.signal}); } finally{ clearTimeout(timer); }
    if(!response.ok) throw Error("HTTP "+response.status);
    if(feeds.has(key)){
      const payload=await response.clone().json();
      if(!Array.isArray(payload?.listings)||!Number.isFinite(Date.parse(payload.generatedAt))) throw Error("Invalid snapshot");
    }
    try{await cache.put(key,response.clone());}catch{/* Storage full. Network result is still usable. */}
    return response;
  }catch{
    const saved=await cache.match(key);
    if(!saved) return Response.error();
    if(!feeds.has(key))return saved;
    return new Response(await saved.text(),{headers:{"Content-Type":"application/json","X-Azka-Offline":"1"}});
  }
}
self.addEventListener("fetch",event=>{
  if(event.request.method!=="GET")return;
  const url=new URL(event.request.url);
  const key=url.origin+url.pathname;
  if(feeds.has(key)||pages.has(key)) event.respondWith(networkFirst(event.request,key));
});
