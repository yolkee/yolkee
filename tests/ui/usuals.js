// Shopping → Order Again: your usual orders as cards (the store's icon, the shop, what, last total); one tap starts the
// order on your Mac's Chrome in its own chat; a card can be removed.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const US=[{id:"u1",site:"ubereats.com",title:"Thai Basil",what:"Pad thai (spicy), spring rolls",total:"$28.40",steps:["Search Thai Basil"],count:3}];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/shopping",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method)(w.__m=w.__m||[]).push([o.method,p]);
    const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
      "/api/identity":{fields:{name:"Yolkee"}},"/api/approvals":{approvals:[]},"/api/purchases":{packages:[],prefs:{},learned:[],suggest:[]},"/api/shopping":{orders:[],searches:[]},
      "/api/usuals":{usuals:US},"/api/usuals/u1/order":{chat:42,task:7},"/api/chats/42":{id:42,title:"Thai Basil · again",messages:[]}};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
 w.eval("loadShopping()");await W(800);
 const card=d.querySelector(".us-card");ok(!!card,"Order Again shows your usual");
 ok(card&&/Thai Basil/.test(card.textContent)&&/Pad thai/.test(card.textContent)&&/\$28\.40/.test(card.textContent),"the shop, what you got and what it cost");
 ok(card&&card.querySelector('[src="/api/site-icon/ubereats.com"],[data-bg*="site-icon/ubereats.com"]')||/site-icon\/ubereats\.com/.test(card?.innerHTML||""),"the store's own icon (its initials until it loads)");
 card.querySelector("[data-usgo]").click();await W(500);
 ok((w.__m||[]).some(m=>m[0]==="POST"&&m[1]==="/api/usuals/u1/order"),"one tap orders it again");
 ok(w.location.hash==="#/chat/42","…and you watch it in its own chat");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
