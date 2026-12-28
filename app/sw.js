// Haelt die App auf dem Geraet. Wetterdaten (*.json) laufen am Service Worker vorbei: Die Seite speichert sie selbst und zeigt ihr Alter an.
const C='angel-1',S=['./','manifest.webmanifest','icon-180.png','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(S.map(u=>new Request(u,{cache:'reload'})))).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('angel-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin||u.pathname.endsWith('.json'))return;
// Seite: hoechstens 3 Sekunden auf das Netz warten, sonst die gespeicherte Fassung
if(e.request.mode==='navigate'){const netz=fetch(e.request).then(async r=>{if(r.ok&&!r.redirected)await(await caches.open(C)).put('./',r.clone());return r});e.waitUntil(netz.catch(()=>{}));
e.respondWith((async()=>{const alt=await caches.match('./');if(!alt)return netz;return Promise.race([netz.then(r=>r.ok?r:alt).catch(()=>alt),new Promise(f=>setTimeout(()=>f(alt),3000))])})());return}
e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request)))});
