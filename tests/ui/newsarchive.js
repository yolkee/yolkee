// News: the times it comes (clock in the header, and a step in the quiz), earlier editions by day.
// Also: Calendar's and Health's titles are plain; long-press on tabs doesn't select text.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[];const iso=t=>{const x=new Date(t);return `${x.getFullYear()}-${String(x.getMonth()+1).padStart(2,"0")}-${String(x.getDate()).padStart(2,"0")}`;};const y=iso(Date.now()-864e5);
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/news":{prefs:{quiz_at:1,topics:["AI"]}},
 "/api/briefing":{topics:[{name:"AI",weight:1}],suggested:[],date:iso(Date.now()),times:["07:00","18:00"],archive:[{date:y,count:2}],
   items:[{id:"br-n1",topic:"AI",title:"Today's story",summary:"s",url:"https://x.org/1",source:"X"},{id:"br-n2",topic:"Crypto",title:"Coin news",summary:"s",url:"https://x.org/9",source:"Z"}]},
 "/api/briefing/archive":{date:y,items:[{id:"o1",topic:"AI",title:"Yesterday's story",summary:"old",url:"https://x.org/2",source:"X"},{id:"o2",topic:"AI",title:"Another one",summary:"",url:"https://x.org/3",source:"Y"}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/news",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const d=dom.window.document,w=dom.window,v=d.querySelector("#v-news");
 v.querySelector('[data-blike="0"]').click();await W(50);ok(v.querySelector('[data-blike="0"]').classList.contains("on")&&v.querySelector('[data-bnope="0"]').classList.contains("off")&&!d.querySelector(".sheet")&&!/More AI/.test(d.body.textContent),"👍 right on the card, remembered quietly (no 'More …' pop-up)");
 v.querySelector('[data-bnope="1"]').click();await W(400);ok(!/Coin news/.test(v.textContent),"👎: that story is gone");
 await W(1700);ok(posts.some(p=>p[0]==="/api/feed/event"&&/br-n1/.test(p[1])&&/"more"/.test(p[1])&&/br-n2/.test(p[1])&&/"hide"/.test(p[1])),"…and it learns what you like");
 const tb=v.querySelector("#brTimes");ok(tb&&/7a · 6p/.test(tb.textContent),"the clock says when news comes (7a · 6p)");
 ok(/Earlier/.test(v.textContent)&&v.querySelector(`[data-bday="${y}"]`)&&/Yesterday/.test(v.textContent)&&/2 stories/.test(v.textContent),"Earlier: yesterday's news is kept");
 v.querySelector(`[data-bday="${y}"]`).click();await W(300);let sh=d.querySelector(".sheet");
 ok(sh&&/Yesterday's story/.test(sh.textContent)&&/Another one/.test(sh.textContent),"tap a day: its stories");
 sh.querySelector(".navbtn.l").click();await W(200);
 tb.click();await W(200);sh=d.querySelector(".sheet");ok(sh&&/Morning & evening/.test(sh.textContent)&&/Only when I open it/.test(sh.textContent),"pick when news comes");
 sh.querySelector('[data-nt="08:00,12:00,18:00"]').click();await W(200);
 ok(posts.some(p=>p[0]==="/api/briefing/times"&&/08:00/.test(p[1])&&/12:00/.test(p[1])),"…three times a day");
 const css=[...d.querySelectorAll("style")].map(s=>s.textContent).join("");
 ok(!/#v-(calendar|health)>\.large::(after|before)/.test(css)&&!/hb-beat|hb-ring|--bpm-s/.test(html),"Calendar and Health: a plain title, no pictures on it");
 ok(/\.tabs \.tab,#drawer,#drawer \.dr-row,\.navrow\{-webkit-user-select:none;user-select:none;-webkit-touch-callout:none/.test(css),"long-press a tab: no text selection or Translate popup");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
