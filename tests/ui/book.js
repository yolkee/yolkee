const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const url=fs.readFileSync("/tmp/link.txt","utf8").trim();const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m);});
let nav="";
const dom=new JSDOM(html,{url:"http://localhost/book/"+url.slice(url.indexOf("#")),runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.DecompressionStream=DecompressionStream;w.Response=Response;}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(800);const d=dom.window.document;
  console.log("title:",d.querySelector("h1")?.textContent,"|",d.querySelector(".sub")?.textContent);
  const days=[...d.querySelectorAll(".day")].map(x=>x.textContent);console.log("days:",days.join(" "));
  d.querySelectorAll(".day")[1].click();await W(50);
  console.log("slots day1:",[...d.querySelectorAll(".slot")].map(x=>x.textContent).join(" "));
  d.querySelectorAll(".slot")[1].click();await W(50);
  d.querySelector("#nm").value="Alex Kim";
  try{d.querySelector("#f").dispatchEvent(new dom.window.Event("submit",{cancelable:true}));}catch(e){}
  await W(50);console.log("after:",d.querySelector("h1")?.textContent,"|",d.querySelector("pre")?.textContent.split("\n").slice(-2).join(" "));
  console.log("busy text leaked?",/title|location/i.test(d.body.textContent));
  console.log("errors:",errs);process.exit(0);})();
