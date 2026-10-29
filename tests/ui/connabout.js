// Connections, plainly: what MCP is, what a connected app can do now (reads on its own, asks first), what connecting
// will change, and Other as a text list of companies' own MCP servers (from the official Registry), plus any link.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const APPS=[{id:"github",name:"GitHub",color:"#24292f",auth:"token",what:"Repos, issues and pull requests",connected:true,tools:2,reads:1},
  {id:"notion",name:"Notion",color:"#191919",auth:"oauth",what:"Pages, notes and databases",about:"Search and read your pages and databases, and add or update pages and to-dos for you.",connected:false,tools:0,reads:0}];
const ABOUT={id:"github",name:"GitHub",what:"Repos, issues and pull requests",account:"",connected:true,auth:"token",host:"api.githubcopilot.com",how:"With a token you made on its site",
  reads:[{name:"search_repositories",label:"Search repositories",desc:"Find repositories"}],changes:[{name:"create_pull_request",label:"Create pull request",desc:"Open a pull request"}]};
const DIR={at:1793200000,items:[{name:"Canva",what:"Designs",site:"canva.com",about:"Find, create and edit your designs, and export them.",url:"https://mcp.canva.com/mcp",host:"mcp.canva.com",connected:false,tile:false},
  {name:"Notion",what:"Pages and databases",url:"https://mcp.notion.com/mcp",host:"mcp.notion.com",connected:false,tile:true}]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};w.confirm=()=>true;
  w.fetch=async(u,o)=>{const p=new URL(String(u),"http://127.0.0.1:8787").pathname;let body={};
    if(o?.method==="POST"){posts.push([p,JSON.parse(o.body||"{}")]);body=p==="/api/connectors/add"?{ok:true,id:"canva"}:{ok:true};
      if(p==="/api/connectors/add")APPS.push({id:"canva",name:"Canva",color:"#8e8e93",auth:"oauth",what:"Designs",connected:false,tools:0,reads:0});}
    else if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/connectors")body={apps:APPS};else if(p==="/api/connectors/github/about")body=ABOUT;else if(p==="/api/connectors/directory")body=DIR;
    else if(p==="/api/chats")body={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body)),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document,top=()=>[...d.querySelectorAll(".sheet")].pop();
  w.eval("connectionsSheet()");await W(500);
  ok(/Model Context Protocol/.test(top().textContent)&&/Claude and ChatGPT/.test(top().textContent),"it says what MCP is");
  top().querySelector('[data-conn="github"]').click();await W(500);
  const t=top().textContent;
  ok(/MCP, GitHub's own server/.test(t)&&/api\.githubcopilot\.com/.test(t)&&/Keychain/.test(t),"a connected app: how it's connected");
  ok(/Reads on its own · 1/.test(t)&&/Search repositories/.test(t)&&/Asks you first · 1/.test(t)&&/Create pull request/.test(t),"exactly what it reads, and what asks first");
  ok(top().querySelector("#abOff")&&top().querySelector("#abRef"),"check again, or disconnect");
  top().querySelector(".navbtn.l")?.click();await W(300);
  [...d.querySelectorAll(".sheet")].pop().querySelector('[data-conn="notion"]').click();await W(300);
  ok(/Search and read your pages/.test(top().textContent)&&/the standard Claude and ChatGPT use/.test(top().textContent)&&!/When you connect it/.test(top().textContent)&&top().querySelector("#ciGo"),"before connecting: what this app's MCP does, in one paragraph");
  top().querySelector(".navbtn.l")?.click();await W(300);
  [...d.querySelectorAll(".sheet")].pop().querySelector("#connAdd").click();await W(500);
  const o=top();
  ok(/Official MCP servers · updated weekly/.test(o.textContent)&&o.querySelector('[data-oa="0"]')&&o.querySelector('[data-oa] .app-badge'),"Other: companies' own servers, each with its icon");
  ok(/Canva/.test(o.textContent)&&!/Pages and databases/.test(o.textContent),"apps that already have a tile aren't repeated");
  o.querySelector('[data-oa="0"]').click();await W(500);
  ok(posts.some(([p,b])=>p==="/api/connectors/add"&&b.url==="https://mcp.canva.com/mcp"&&b.name==="Canva"&&/Find, create/.test(b.about)),"tap one: it's added, then connected");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
