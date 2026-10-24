// No search or ask box on the pages: the message field at the bottom does both. On a list page, typing there searches
// the page right away (People: everyone in Contacts, even past the first 60); ↑ asks Yolkee, who knows which page it was.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[];const pr=(k,n)=>({key:k,handle:k,name:n,relation:"",contact:"",days:null,bday_in:null,birthday:"",about:[],likes:[],gifts:[],notes:[],yolkee:false});
const book=[...Array(80)].map((_,i)=>pr("b"+i,"Aaron "+String(i).padStart(2,"0"))).concat([pr("sy","Jordan Ray")]);
const now=Date.now()/1000;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/friends":{on:false},
 "/api/notebook":{items:[{id:"n1",kind:"note",title:"Milk and eggs",preview:"",ts:now},{id:"n2",kind:"note",title:"Call the dentist",preview:"",ts:now}]},
 "/api/people":{contacts:true,error:"",people:[{...pr("st","Jordan Kim"),close:3,n:500,days:1},{...pr("mo","Mom"),close:3,days:0}],book}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    const body=p==="/api/tasks"?{id:9,chat_id:4}:R[p]||{ok:true};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;let v=d.querySelector("#v-friends");
 const inp=d.querySelector("#input"),type=async t=>{inp.value=t;inp.dispatchEvent(new w.Event("input",{bubbles:true}));await W(300);};
 ok(!v.querySelector(".ai-ask")&&/Search or ask/.test(inp.placeholder),"People: no box on the page; the field below says 'Search or ask'");
 const vis=r=>{for(let e=r;e&&e!==v;e=e.parentElement)if(w.getComputedStyle(e).display==="none")return false;return true;};
 const shown=()=>[...v.querySelectorAll(".pp-row")].filter(vis).map(r=>r.querySelector("b").textContent);
 const before=shown();   // what the page shows before any search (the rest of Contacts is folded into People You Know)
 ok(!before.includes("Jordan Ray"),"before searching: just the first 60 contacts");
 await type("jordan ray");
 ok(JSON.stringify(shown())==='["Jordan Ray"]',"type 'jordan ray' below → just him, found right away (past the first 60): "+shown().join(","));
 await type("jordan");ok(shown().length===2,"'jordan' → both Jordans");
 await type("zzzz");
 ok(/nobody here by that name/.test(v.querySelector("#pplRes")?.textContent||"")&&v.querySelector("#pplAskQ"),"nothing found → says so, with Ask Yolkee right there");
 await type("");ok(!v.querySelector("#pplRes")&&before.length&&JSON.stringify(shown())===JSON.stringify(before),"clear the field → the whole page is back");
 await type("who should I catch up with");d.querySelector("#send").click();await W(700);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/catch up with/.test(p[1])&&/people in my life/.test(p[1])),"↑ → a message to Yolkee, about People");
 w.location.hash="#/notes";await W(900);v=d.querySelector("#v-notes");
 ok(!v.querySelector(".ai-ask"),"Notes: no box either");
 await type("dentist");
 const rows=[...v.querySelectorAll("[data-nb]")].filter(vis).map(x=>x.textContent);
 ok(rows.some(t=>/dentist/.test(t))&&!rows.some(t=>/Milk/.test(t)),"Notes: typing below filters the notes");
 await type("qqqq");await W(500);   /* Notes looks on the Mac too (250ms later) before saying nothing matched */ ok(/No matches/.test(v.querySelector(".aa-none")?.textContent||""),"no match → a quiet 'No matches', ↑ asks");
 await type("");ok(!v.querySelector(".aa-none")&&!v.classList.contains("aa-searching"),"clear it → everything back");
 w.location.hash="#/calendar";await W(800);
 ok(!d.querySelector("#v-calendar .ai-ask")&&d.querySelector("#input").placeholder==="Message Yolkee","Calendar: no box, the field says Message Yolkee");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
