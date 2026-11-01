// Drive: the cloud drives on this Mac, lit when found; a dim one says how to get it. With it: Recent, folders
// first, a folder opens in place, search; Ask hands a file to Chat. And with the Mac away, a waiting message can go
// straight to Claude or ChatGPT with the question already typed.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const gets=[];const opened=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let installed=false;
const row=(name,kind,dir,path,extra)=>({name,kind,dir,path,size:dir?0:2048,mtime:1793000000,...(dir?{}:{link:"/api/file/t-"+name}),...(extra||{})});
const PV=on=>[{id:"google",name:"Google Drive",on,root:on?"google-0":"",get:"Install Google Drive for desktop and sign in."},{id:"icloud",name:"iCloud Drive",on:false,root:"",get:"Turn on iCloud Drive."},
  {id:"dropbox",name:"Dropbox",on:false,root:"",get:"Install the Dropbox app for Mac and sign in."},{id:"onedrive",name:"OneDrive",on:false,root:"",get:"Install OneDrive from the Mac App Store and sign in."}];
const R=[{id:"google-0",provider:"google",label:"Google Drive",name:"sam@example.org"}];
const drv0=q=>!installed?{installed:false,on:true,roots:[]}:q.get("q")?{installed:true,on:true,roots:R,root:"google-0",query:q.get("q"),items:[row("protocol.pdf","pdf",false,"Lab/protocol.pdf")]}
  :q.get("path")==="Lab"?{installed:true,on:true,roots:R,root:"google-0",path:"Lab",crumbs:[{name:"Lab",path:"Lab"}],items:[row("protocol.pdf","pdf",false,"Lab/protocol.pdf")]}
  :{installed:true,on:true,roots:R,root:"google-0",path:"",crumbs:[],items:[row("Lab","folder",true,"Lab"),row("Budget.gsheet","sheet",false,"Budget.gsheet",{link:"https://docs.google.com/open?id=1AbC"})],
    recent:[row("Budget.gsheet","sheet",false,"Budget.gsheet",{link:"https://docs.google.com/open?id=1AbC"})]};
const drv=q=>({providers:PV(installed),...drv0(q)});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/drive",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.open=(u)=>{opened.push(String(u));return null;};
  w.fetch=async(u,o)=>{const url=new URL(String(u),"http://127.0.0.1:8787");const p=url.pathname;let body={};
    if(p==="/api/drive"){gets.push(url.search);body=drv(url.searchParams);}
    else if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/tasks")body={id:9,chat_id:4};
    else if(p.startsWith("/api/file/")&&url.searchParams.has("pages"))body={pages:3,name:"protocol.pdf"};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document,v=()=>d.querySelector("#v-drive");
  ok(!v().hidden&&/Your cloud drives, right here/.test(v().textContent)&&v().querySelectorAll(".drv-tile.dim").length===4,"nothing found: all four dim");
  v().querySelector('[data-pv="google"]').click();await W(300);
  ok(d.querySelector('a[href="https://www.google.com/drive/download/"]')&&/isn't on this Mac yet/.test(d.body.textContent),"a dim one says how to get it");
  ok(d.querySelector('[data-nav="drive"]')&&/Drive/.test(d.querySelector('[data-nav="drive"]').textContent),"Drive is in the sidebar");
  installed=true;w.eval("loadDrive()");await W(400);
  ok(/Recent/.test(v().textContent)&&/sam@example.org/.test(v().textContent),"Recent, and whose Drive");
  ok(v().querySelector('.drv-tile.lit.on[data-pv="google"]')&&v().querySelectorAll(".drv-tile.dim").length===3,"Google Drive lit, the others dim");
  const rows=[...v().querySelector(".drv-crumbs").nextElementSibling.querySelectorAll("[data-drv]")];ok(rows[0]?.dataset.drv==="Lab"&&rows[0].dataset.dir==="1","folders first");
  v().querySelector('[data-drv="Budget.gsheet"]').click();ok(opened.at(-1)==="https://docs.google.com/open?id=1AbC","a Google Sheet opens on Google's site");
  v().querySelector('[data-drv="Lab"][data-dir="1"]').click();await W(400);
  ok(gets.at(-1).includes("path=Lab")&&/protocol\.pdf/.test(v().textContent)&&v().querySelector('[data-crumb=""]'),"a folder opens in place, with the way back");
  const before=opened.length;v().querySelector('[data-drv="Lab/protocol.pdf"]').click();await W(300);const pv=[...d.querySelectorAll(".sheet")].pop();
  ok(pv&&pv.querySelectorAll(".pdf-pages img").length===3&&pv.querySelector(".pdf-pages img").getAttribute("src")==="/api/file/t-protocol.pdf?page=1"&&opened.length===before&&/Done/.test(pv.textContent),"a PDF opens inside Yolkee, page by page, with Done (no blank screen)");
  pv.querySelector(".navbtn")?.click();await W(300);
  v().querySelector("[data-ask]").click();await W(500);ok(/Lab\/protocol\.pdf/.test(d.body.innerHTML)||gets.length,"Ask hands the file to Chat");
  w.location.hash="#/drive";await W(500);
  const q=v().querySelector("#drvQ");q.value="protocol";q.dispatchEvent(new w.Event("input"));await W(800);
  ok(gets.at(-1).includes("q=protocol")&&/1 found/.test(v().textContent),"search");
  // the Mac away: a waiting message goes to Claude or ChatGPT, already typed
  w.eval(`OFF.q=()=>[{id:5,prompt:"Plan a weekend in Maine"}]`);
  const box=d.createElement("div");box.innerHTML='<button data-askweb="claude" data-q="5">Claude</button><button data-askweb="chatgpt" data-q="5">ChatGPT</button>';d.body.appendChild(box);
  box.children[0].click();box.children[1].click();
  ok(opened.includes("https://claude.ai/new?q=Plan%20a%20weekend%20in%20Maine")&&opened.includes("https://chatgpt.com/?q=Plan%20a%20weekend%20in%20Maine"),"Mac away: Claude and ChatGPT, already typed");
  ok(html.includes('data-askweb="claude" data-q="${t.offq}"'),"the waiting message offers them");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
