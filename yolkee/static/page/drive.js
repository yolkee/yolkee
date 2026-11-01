/* ---------- Drive: the cloud drives syncing to your Mac, found by themselves; lit when found (read-only) ---------- */
const DRV={root:"",path:"",q:""};
const DRV_PV={google:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8.2 3.5h7.6l6 10.4h-7.6z" fill="#ffba00"/><path d="M8.2 3.5 2.2 13.9l3.8 6.6 6-10.4z" fill="#00ac47"/><path d="M6 20.5h12l3.8-6.6H9.8z" fill="#2684fc"/></svg>',
  icloud:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 18.5h10.5a4 4 0 0 0 .6-7.95A5.6 5.6 0 0 0 7.4 9.1 4.7 4.7 0 0 0 7 18.5z" fill="#3e9bff"/></svg>',
  dropbox:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3.8 2 7l5 3.2L12 7zm10 0L12 7l5 3.2L22 7zM2 13.4l5 3.2 5-3.2-5-3.2zm15-3.2-5 3.2 5 3.2 5-3.2zM7 17.7l5 3.2 5-3.2-5-3.2z" fill="#0061fe"/></svg>',
  onedrive:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9.6 9.2a5 5 0 0 1 9 1.9 3.6 3.6 0 0 1 .3 7.2H8.3z" fill="#0364b8"/><path d="M9.6 9.2 8.3 18.3H5a3.5 3.5 0 0 1-.5-7 4.6 4.6 0 0 1 5.1-2.1z" fill="#1490df"/></svg>'};
function drvTiles(d,cur){return `<div class="section"><div class="drv-pv">${(d.providers||[]).map(p=>`<button class="drv-tile ${p.on?"lit":"dim"} ${cur&&cur.provider===p.id?"on":""}" data-pv="${p.id}" aria-label="${esc(p.name)}${p.on?"":", not on this Mac"}">
  <span class="drv-logo">${DRV_PV[p.id]||""}</span><span>${esc(p.name)}</span></button>`).join("")}</div></div>`;}
function drvBindTiles(el,d){el.querySelectorAll("[data-pv]").forEach(b=>b.onclick=()=>{const p=(d.providers||[]).find(x=>x.id===b.dataset.pv);if(!p)return;
  if(p.on){DRV.root=p.root;DRV.path="";DRV.q="";loadDrive();return;}
  sheet({title:p.name,left:"Done",body:`<div class="drv-empty"><span class="drv-logo big">${DRV_PV[p.id]||""}</span><b>${esc(p.name)} isn't on this Mac yet</b>
    <span>${esc(p.get)} It shows up here by itself, and ${esc(name())} can find and read your files, without your password.</span>
    ${p.id==="google"?`<a class="btn-wide" href="https://www.google.com/drive/download/" target="_blank" rel="noopener">Get Google Drive for Desktop</a>`:""}</div>`});});}
const DRV_IC={folder:['#0a84ff','<path d="M3 7.5a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'],
  doc:['#1a73e8','<path d="M7 3h7l4 4v14H7z"/><path d="M9.5 12h6M9.5 15.5h6M9.5 8.5h3"/>'],sheet:['#188038','<rect x="5" y="4" width="14" height="16" rx="2"/><path d="M5 10h14M5 15h14M10 4v16"/>'],
  slides:['#f29900','<rect x="4" y="5" width="16" height="12" rx="2"/><path d="M12 17v3M9 20h6"/>'],pdf:['#ea4335','<path d="M7 3h7l4 4v14H7z"/><path d="M9.5 15h5"/>'],
  image:['#a142f4','<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M5 17l5-5 4 4 2-2 3 3"/>'],
  video:['#ff375f','<rect x="3" y="6" width="13" height="12" rx="2.5"/><path d="M16 10.5 21 7.5v9l-5-3"/>'],audio:['#ff9f0a','<path d="M9 18V6l10-2v12"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="16" r="2"/>'],
  zip:['#8e8e93','<path d="M7 3h10v18H7z"/><path d="M12 5v2M12 9v2M12 13v2"/>'],file:['#8e8e93','<path d="M7 3h7l4 4v14H7z"/>']};
function drvIcon(k){const [c,p]=DRV_IC[k]||DRV_IC.file;return `<span class="drv-ic" style="background:${c}">${I(p)}</span>`;}
function drvSize(n){return !n?"":n<1024?`${n} B`:n<1048576?`${Math.round(n/1024)} KB`:n<1073741824?`${(n/1048576).toFixed(1)} MB`:`${(n/1073741824).toFixed(1)} GB`;}
function drvWhen(t){if(!t)return "";const d=new Date(t*1000),n=new Date();return d.toDateString()===n.toDateString()?d.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})
  :d.getFullYear()===n.getFullYear()?d.toLocaleDateString("en-US",{month:"short",day:"numeric"}):d.toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"});}
function drvRow(it,where){const sub=it.dir?"Folder":[drvWhen(it.mtime),it.cloud?"In iCloud, not downloaded":drvSize(it.size),where&&it.path.includes("/")?it.path.split("/").slice(0,-1).join(" › "):""].filter(Boolean).join(" · ");
  return `<div class="row tap drv-row" data-drv="${esc(it.path)}" data-dir="${it.dir?1:""}" data-link="${esc(it.link||"")}" role="button" tabindex="0">${drvIcon(it.kind)}
    <span class="txt"><b>${esc(it.name)}</b><small>${esc(sub)}</small></span>${it.dir?CHEV:`<button class="pill-btn drv-ask" data-ask="${esc(it.path)}">Ask</button>`}</div>`;}
async function loadDrive(){
  const el=$("#v-drive");
  const qs=`?root=${encodeURIComponent(DRV.root)}&path=${encodeURIComponent(DRV.path)}${DRV.q?`&q=${encodeURIComponent(DRV.q)}`:""}`;
  let d; try{d=await api("/api/drive"+qs);}catch(e){el.innerHTML=`<div class="large">Drive</div>${failHTML(e)}`;failBind(el,()=>loadDrive());return;}
  if(!d.installed){el.innerHTML=`<div class="large">Drive</div>${drvTiles(d)}
    <div class="drv-empty"><b>Your cloud drives, right here</b><span>When Google Drive, iCloud Drive, Dropbox or OneDrive syncs to your Mac, it lights up here by itself, and ${esc(name())} can find and read your files, without your password.</span></div>`;
    drvBindTiles(el,d);return;}
  if(!d.on){el.innerHTML=`<div class="large">Drive</div>${drvTiles(d)}<div class="drv-empty"><b>Drive is off</b><span>Let ${esc(name())} read your cloud drive folders.</span>
    <button class="btn-wide" id="drvOn">Turn On</button></div>`;drvBindTiles(el,d);
    $("#drvOn").onclick=async()=>{try{await post("/api/switch",{name:"drive",on:true});loadDrive();}catch(e){toast(e.message);}};return;}
  const acct=d.roots.find(r=>r.id===d.root)||d.roots[0];DRV.root=acct.id;const same=d.roots.filter(r=>r.provider===acct.provider);
  const crumbs=[`<button class="drv-crumb" data-crumb="">${esc(acct.provider==="google"?"My Drive":acct.label)}</button>`,...(d.crumbs||[]).map(c=>`<button class="drv-crumb" data-crumb="${esc(c.path)}">${esc(c.name)}</button>`)].join(`<span class="drv-sep">›</span>`);
  el.innerHTML=`<div class="large">Drive</div>
    ${drvTiles(d,acct)}
    ${same.length>1?`<div class="seg" style="margin:0 16px 10px">${same.map(r=>`<button data-acct="${esc(r.id)}" class="${r.id===acct.id?"on":""}">${esc(r.name)}</button>`).join("")}</div>`:acct.name!==acct.label&&acct.provider!=="icloud"?`<p class="foot" style="margin:-4px 16px 10px">${esc(acct.name)}</p>`:""}
    <div class="drv-search"><input class="inp" id="drvQ" type="search" placeholder="Search names and what's inside" value="${esc(DRV.q)}" autocomplete="off"></div>
    ${DRV.q?`<div class="section">${secH(`${d.items.length} found`)}<div class="list">${d.items.length?d.items.map(x=>drvRow(x,true)).join(""):`<div class="row"><span class="txt"><small>Nothing matches “${esc(DRV.q)}”.</small></span></div>`}</div></div>`
    :`${!DRV.path&&(d.recent||[]).length?`<div class="section">${secH("Recent")}<div class="list">${d.recent.slice(0,6).map(x=>drvRow(x,true)).join("")}</div></div>`:""}
    <div class="section"><div class="drv-crumbs">${crumbs}</div><div class="list">${d.items.length?d.items.map(x=>drvRow(x,false)).join(""):`<div class="row"><span class="txt"><small>This folder is empty.</small></span></div>`}</div>
      ${d.more?`<p class="foot">${d.more} more not shown. Search to find them.</p>`:""}</div>`}
    <p class="foot" style="text-align:center">Read from the drive folders on your ${esc(d.mac||"Mac")}.</p><div style="height:24px"></div>`;
  let t;const q=$("#drvQ");q.oninput=()=>{clearTimeout(t);t=setTimeout(()=>{DRV.q=q.value.trim();loadDrive().then(()=>{const n=$("#drvQ");if(n){n.focus();n.setSelectionRange(n.value.length,n.value.length);}});},350);};
  drvBindTiles(el,d);
  el.querySelectorAll("[data-acct]").forEach(b=>b.onclick=()=>{DRV.root=b.dataset.acct;DRV.path="";DRV.q="";loadDrive();});
  el.querySelectorAll("[data-crumb]").forEach(b=>b.onclick=()=>{DRV.path=b.dataset.crumb;loadDrive();});
  el.querySelectorAll("[data-ask]").forEach(b=>b.onclick=e=>{e.stopPropagation();askChat(`Read “${b.dataset.ask}” in my ${acct.label}${acct.name!==acct.label&&acct.provider!=="icloud"?` (${acct.name})`:""} and tell me what's in it.`,"Drive");});
  el.querySelectorAll("[data-drv]").forEach(r=>{const go=()=>{if(r.dataset.dir){DRV.path=r.dataset.drv;DRV.q="";loadDrive();scrollTo(0,0);}else if(r.dataset.link&&/\.pdf$/i.test(r.dataset.drv)&&r.dataset.link.startsWith("/api/file/"))pdfView(r.dataset.link,r.querySelector("b")?.textContent||"PDF");else if(r.dataset.link)window.open(r.dataset.link,"_blank","noopener");};
    r.onclick=go;r.onkeydown=e=>{if(e.key==="Enter")go();};});
}
/* a PDF opens inside Yolkee: its pages drawn on the Mac, one picture each, with Done to go back (a phone's
   Home Screen app can't show a PDF itself: the screen just goes white) */
async function pdfView(link,title){let n=0,why="";
  try{const j=await api(link+"?pages=1");n=j.pages||0;why=j.why||"";}catch(e){toast(e.message);return;}
  if(!n){toast(why||"Couldn't open this PDF.");return;}
  sheet({title,left:"Done",body:`<div class="pdf-pages">${Array.from({length:n},(_,i)=>`<img loading="lazy" alt="Page ${i+1}" src="${esc(link)}?page=${i+1}">`).join("")}</div>`});}
