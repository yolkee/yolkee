// The iPhone app (yolkee://): tapping a file in a chat opens a five-minute link to it in the iPhone's viewer,
// because the session can't go along. In a browser, the file opens as before. A web page opens in a sheet, scripts off.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const run=async(url,href="/api/files/12/report.pdf")=>{const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
  const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
    "/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee"}},"/api/share-link":{url:"/f/1/ab/cd",abs:"https://mac.example.ts.net/f/1/ab/cd",expires_in:300},"/api/files/12/poster.html":"<h1>Daily Poster</h1>"};
  const dom=new JSDOM(html,{url,runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
    beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
      w.open=(u,t)=>{(w.__open=w.__open||[]).push(u);return null;};
      w.fetch=async(u,o)=>{if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0].replace(/^yolkee:\/\/app/,"");return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{})),text:async()=>String(R[p]||"")};};
      w.EventSource=class{close(){}addEventListener(){}};}});
  await new Promise(r=>setTimeout(r,2500));const d=dom.window.document,w=dom.window;
  const a=d.createElement("a");a.className="file";a.href=href;a.innerHTML=`<span class="nm">${href.split("/").pop()}<br><small>5 KB</small></span>`;d.body.appendChild(a);
  const ev=new w.MouseEvent("click",{bubbles:true,cancelable:true});a.dispatchEvent(ev);await new Promise(r=>setTimeout(r,300));
  return {w,prevented:ev.defaultPrevented};};
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{
  const app=await run("yolkee://app/#/chat");
  const p=(app.w.__p||[]).find(x=>x[0].endsWith("/api/share-link"));
  ok(app.prevented&&p&&JSON.parse(p[1]).path==="/api/files/12/report.pdf","in the iPhone app a file asks for a short link");
  ok((app.w.__open||[])[0]==="https://mac.example.ts.net/f/1/ab/cd","…and opens it in the iPhone's viewer");
  const web=await run("http://127.0.0.1:8787/#/chat");
  ok(!web.prevented&&!(web.w.__p||[]).some(x=>x[0].endsWith("/api/share-link")),"in a browser the file opens as before");
  for(const u of ["yolkee://app/#/chat","http://127.0.0.1:8787/#/chat"]){
    const pg=await run(u,"/api/files/12/poster.html"),f=pg.w.document.querySelector(".sheet iframe.html-view");
    ok(pg.prevented&&f&&f.getAttribute("sandbox")==="allow-same-origin"&&/Daily Poster/.test(f.srcdoc)&&!(pg.w.__p||[]).length,`a web page opens in a sandboxed sheet (${u.split(":")[0]})`);
    ok(pg.w.document.querySelector(".sheet-nav b")?.textContent==="poster.html","…titled with its name");}
  console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
