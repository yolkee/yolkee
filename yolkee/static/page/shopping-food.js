/* ---------- Shopping: say what you want → top 6 products and what each store charges → pick → Yolkee buys
   (you approve the total on your phone) → watch it arrive ---------- */
let SHOP={};
const SHOP_STEPS=[["ordered","Ordered"],["shipped","Shipped"],["out_for_delivery","Out for delivery"],["delivered","Delivered"]];
const shopUsd=v=>v==null?"":"$"+(+v).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
const STORE_DOM={amazon:"amazon.com",walmart:"walmart.com",target:"target.com","best buy":"bestbuy.com",bestbuy:"bestbuy.com",costco:"costco.com",ebay:"ebay.com",
  apple:"apple.com","home depot":"homedepot.com",lowes:"lowes.com","lowe's":"lowes.com",macys:"macys.com","macy's":"macys.com",nordstrom:"nordstrom.com",sephora:"sephora.com",
  ulta:"ulta.com",wayfair:"wayfair.com",kohls:"kohls.com","kohl's":"kohls.com",newegg:"newegg.com","b&h":"bhphotovideo.com",rei:"rei.com",nike:"nike.com",adidas:"adidas.com",cvs:"cvs.com",walgreens:"walgreens.com",chewy:"chewy.com",etsy:"etsy.com"};
function storeDom(o){try{if(o.url)return new URL(o.url).hostname.replace(/^www\./,"");}catch{}const k=(o.store||"").toLowerCase();return STORE_DOM[k]||Object.entries(STORE_DOM).find(([n])=>k.includes(n))?.[1]||k.replace(/[^a-z0-9]/g,"")+".com";}
const shopImg=(src,cls)=>src?`<img class="${cls}" src="${esc(src)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.outerHTML='<span class=&quot;sp-nopic&quot;>${I('<path d="M6 7h12l1 13H5z"/><path d="M9 7V6a3 3 0 0 1 6 0v1"/>').replace(/"/g,"&quot;")}</span>'">`:`<span class="sp-nopic">${I('<path d="M6 7h12l1 13H5z"/><path d="M9 7V6a3 3 0 0 1 6 0v1"/>')}</span>`;
function shopWhen(o){const idx=SHOP_STEPS.findIndex(x=>x[0]===o.status);
  if(o.status==="delivered"){const e=(o.events||[]).find(x=>x.status==="delivered");return ["Delivered",e?new Date(e.at*1000).toLocaleDateString("en-US",{weekday:"long",month:"short",day:"numeric"}):""];}
  if(o.status==="out_for_delivery")return ["Arriving today","Out for delivery"];
  const eta=o.eta?new Date(o.eta+"T12:00").toLocaleDateString("en-US",{weekday:"long",month:"short",day:"numeric"}):"";
  return [eta?`Arriving ${eta.split(",")[0]}`:SHOP_STEPS[idx]?.[1]||"Ordered", eta?eta.split(",").slice(1).join(",").trim():(o.status==="shipped"?"On its way":"Preparing to ship")];}
// One order, at a glance: the store, the item, when it comes, and a line Ordered → Shipped → Out for delivery → Delivered
const SHIP_STEPS=[["ordered","Ordered"],["shipped","Shipped"],["out_for_delivery","Out for Delivery"],["delivered","Delivered"]];
// Add to Calendar in a chat: straight into your calendar (on the Mac, so it's on your iPhone too), no file, no web address
const CAL_ADDED=new Set();
document.addEventListener("click",async e=>{const b=e.target.closest?.("[data-updnow]");if(!b||b.disabled)return;e.preventDefault();   // one tap in the chat: the same Restart & Update
  b.disabled=true;b.textContent="Starting…";
  try{const j=await withFace(f=>post("/api/dev/update",f));if(j&&j.queued){toast("Installs when the developer finishes",true);return;}b.textContent="Updating…";toast("Updating. Yolkee restarts by itself.",true);}
  catch(er){b.disabled=false;b.textContent="Update Now";toast(er.message);}});
document.addEventListener("click",async e=>{const b=e.target.closest?.("[data-addcal]");if(!b||b.disabled)return;e.preventDefault();
  let ev;try{ev=JSON.parse(b.dataset.addcal);}catch{return;}b.disabled=true;const sp=b.querySelector("span");sp.textContent="Adding…";
  try{await post("/api/calendar",ev);CAL_ADDED.add(ev.title+"|"+ev.start);sp.textContent="Added ✓";try{confetti();}catch{}toast(`✓ ${ev.title} is on your calendar`,true);}
  catch(er){b.disabled=false;sp.textContent="Add to Calendar";toast(er.message);}});
const NEWS_LIKED=new Set((()=>{try{return JSON.parse(localStorage.newsLiked||"[]")}catch(_){return[]}})());
function shipCard({title,store,dom,status,head,sub,attr}){
  const pick=status==="ready_for_pickup"||status==="picked_up", late=status==="delayed";
  const steps=pick?[...SHIP_STEPS.slice(0,3),["ready_for_pickup","Pickup"]]:SHIP_STEPS;
  const at=pick?3:late?1:Math.max(0,steps.findIndex(x=>x[0]===status)), done=status==="delivered"||status==="picked_up";
  const tone=done?"done":pick?"pick":late?"late":"go";
  return `<button class="sh-card ${tone}" ${attr||""}>
    <div class="sh-top">${siteBadge(dom||"",38,store||title)}<span class="sh-t"><b>${esc(title)}</b><small>${esc(store||"")}</small></span>
      <span class="sh-when"><b>${esc(late?"Delayed":head||"")}</b>${sub?`<small>${esc(sub)}</small>`:""}</span></div>
    <div class="sh-line" style="--p:${at/(steps.length-1)}">${steps.map(([k,l],i)=>`<i class="${i<at||done?"on":i===at?"now":""}"><em>${esc(l)}</em></i>`).join("")}</div></button>`;}
/* ---------- Shopping: your preferences on top, then what you bought in the last 6 months (read from your order emails and texts).
   Buying happens by asking Yolkee; this page is the record, kept clean. ---------- */
// Preferences are picked, not typed: tap what fits (your history's suggestions first, marked ✦); "Other" only if nothing does
const PF={
  shopping:[["sizes","Sizes","groups",[["Tops",["XS","S","M","L","XL","XXL"]],["Pants",["28","30","32","34","36","38"]],["Shoes",["6","7","8","9","10","11","12"]]]],
    ["brands","Brands I like","list",["Apple","Nike","Uniqlo","Patagonia","Muji","Lululemon","Zara","Adidas","Everlane"]],
    ["interests","Shop for","list",["Groceries","Clothes","Shoes","Electronics","Home","Beauty","Books","Sports","Pets","Kids"]],
    ["stores","Stores","list",["Amazon","Target","Costco","Walmart","Trader Joe's","Whole Foods","Best Buy","IKEA"]],
    ["budget","Budget","pick",["Best value","Balanced","Premium"]],
    ["avoid","Avoid","multi",["Fast fashion","Plastic packaging","Animal testing","Leather","Strong fragrance","Single-use plastic"]],
    ["notes","Notes","multi",["Free returns","Fast shipping","Eco-friendly","Buy used when I can","Ask me before anything over $100"]]],
  food:[["allergies","Allergies","list",["Peanuts","Tree nuts","Shellfish","Fish","Eggs","Milk","Gluten","Soy","Sesame"]],
    ["diet","How I eat","pick",["Everything","Vegetarian","Vegan","Pescatarian","Halal","Kosher","No pork"]],
    ["avoid","Don't like","list",["Cilantro","Mushrooms","Olives","Coconut","Raw fish","Blue cheese","Eggplant","Onions","Liver","Tofu"]],
    ["loves","Love","list",["Sushi","Noodles","Dumplings","Pizza","Tacos","Curry","Salads","Dessert","Coffee"]],
    ["spice","Spice","pick",["Mild","Medium","Hot"]],
    ["cuisines","Cuisines","list",["Chinese","Japanese","Korean","Thai","Indian","Italian","Mexican","American","Mediterranean","French"]]],
  travel:[["home_airport","Home airport","one",[]],["seat","Seat","pick",["Window","Aisle","No preference"]],["cabin","Cabin","pick",["Economy","Premium Economy","Business","First"]],
    ["airlines","Airlines","list",["Delta","United","American","JetBlue","Southwest","Alaska"]],["hotels","Hotels","list",["Marriott","Hilton","Hyatt","IHG","Four Seasons","Airbnb","Boutique hotels"]],
    ["loyalty","Loyalty programs","multi",["Delta SkyMiles","United MileagePlus","American AAdvantage","JetBlue TrueBlue","Marriott Bonvoy","Hilton Honors","World of Hyatt"]],
    ["food","Food","multi",["No restrictions","Vegetarian","Vegan","Gluten-free","Dairy-free","No pork","Halal","Kosher","No shellfish","Nut allergy"]],
    ["notes","Notes","multi",["Nonstop only","No red-eyes","Quiet room","High floor","Early check-in","Late checkout"]]]};
function prefsCard(kind,prefs,learned,sug){const L=PF[kind],has=k=>{const v=prefs[k];return Array.isArray(v)?v.length:!!v;};
  const val=k=>{const v=prefs[k];return Array.isArray(v)?v.join(", "):v||"";}, sg=k=>((sug||{})[k]||[]).slice(0,3).join(", ");
  // folded into one line at the top: you set them once and rarely look; tap to see and change them
  const set=L.filter(([k])=>has(k)), n=L.reduce((a,[k])=>a+((sug||{})[k]||[]).length,0);
  const sum=set.length?set.slice(0,3).map(([k])=>val(k)).join(" · "):"Not set yet";
  return `<div class="section pf-fold"><details class="pf-det"><summary class="row tap"><span class="txt"><b>Your Preferences</b><small>${esc(sum)}</small></span>
    ${n&&set.length<L.length?`<i class="pf-n">✦ ${n}</i>`:""}<span class="pf-chev">${CHEV}</span></summary><div class="list pf-list">${L.map(([k,l])=>`<button class="row tap pf-row" data-pf="${kind}|${k}"><span class="txt"><b>${esc(l)}</b></span>
    <span class="val ${has(k)?"":"pf-empty"}">${has(k)?esc(val(k)):`Add${((sug||{})[k]||[]).length?` <i class="pf-n">✦ ${((sug||{})[k]||[]).length}</i>`:""}`}</span>${CHEV}</button>`).join("")}</div></details></div>`;}
function bindPrefs(el,kind,prefs,sug,reload){el.querySelectorAll("[data-pf]").forEach(b=>b.onclick=()=>{const [,k]=b.dataset.pf.split("|");prefSheet(kind,k,prefs,sug,reload);});}
function prefSheet(kind,k,prefs,sugAll,reload){const [,label,type,opt]=PF[kind].find(x=>x[0]===k);const v=prefs[k], from=kind==="shopping"?"orders":"trips";
  const sug=(sugAll||{})[k]||[];
  const saveIt=async val=>{try{const j=await post("/api/prefs/"+kind,{[k]:val});Object.assign(prefs,j.prefs);reload();return true;}catch(e){toast(e.message);return false;}};
  const clearBtn=v&&(!Array.isArray(v)||v.length)?`<div class="section"><div class="list"><button class="row tap" data-clear><span class="txt"><b style="color:var(--red)">Clear</b></span></button></div></div>`:"";
  const bindClear=(el,close)=>{const c=el.querySelector("[data-clear]");if(c)c.onclick=async()=>{if(await saveIt(type==="list"?[]:""))close();};};
  if(type==="pick")return sheet({title:label,left:"Cancel",body:`<div class="section" style="margin-top:12px"><div class="list">${opt.map(o=>`<button class="row tap" data-opt="${esc(o)}"><span class="txt"><b>${esc(o)}</b>${sug.includes(o)&&v!==o?`<small class="pf-hint">✦ From your ${from}</small>`:""}</span>${v===o?`<span class="chk">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}</span>`:""}</button>`).join("")}</div></div>${clearBtn}`,
    onOpen:(el,close)=>{bindClear(el,close);el.querySelectorAll("[data-opt]").forEach(b=>b.onclick=async()=>{if(await saveIt(b.dataset.opt))close();});}});
  // chips: picked ones on; suggestions first (✦), then common choices; "Other" adds your own
  const cur=type==="list"?[...(v||[])]:String(v||"").split(/\s*[,·]\s*/).filter(Boolean);
  const groups=type==="groups"?opt:null; let picked=new Set(cur);
  const gpick={};if(groups)cur.forEach(x=>{const m=x.match(/^(\w+)\s+(.+)$/);if(m)gpick[m[1]]=m[2];});
  const choices=type==="one"?[...new Set([...sug,...(v?[v]:[])])]:[...new Set([...sug,...(opt||[]),...cur])];
  const draw=el=>{
    if(groups){el.querySelector("#pfChips").innerHTML=groups.map(([g,L])=>`<div class="pf-g"><small>${esc(g)}</small><div>${L.map(x=>`<button class="pf-chip ${gpick[g]===x?"on":""}" data-g="${esc(g)}" data-x="${esc(x)}">${esc(x)}</button>`).join("")}</div></div>`).join("");
      el.querySelectorAll("[data-g]").forEach(b=>b.onclick=()=>{const g=b.dataset.g;gpick[g]=gpick[g]===b.dataset.x?"":b.dataset.x;draw(el);});return;}
    el.querySelector("#pfChips").innerHTML=choices.map(x=>`<button class="pf-chip ${picked.has(x)?"on":""}" data-c="${esc(x)}">${sug.includes(x)?"✦ ":""}${esc(x)}</button>`).join("")
      +`<button class="pf-chip pf-other" id="pfOther">+ Other</button>`;
    el.querySelectorAll("[data-c]").forEach(b=>b.onclick=()=>{const x=b.dataset.c;if(type==="one"){picked=new Set(picked.has(x)?[]:[x]);}else picked.has(x)?picked.delete(x):picked.add(x);draw(el);});
    el.querySelector("#pfOther").onclick=()=>{const r=el.querySelector("#pfInRow");r.hidden=false;el.querySelector("#pfIn").focus();};};
  const value=()=>groups?Object.entries(gpick).filter(([,x])=>x).map(([g,x])=>`${g} ${x}`).join(" · "):type==="list"?[...picked]:type==="one"?([...picked][0]||""):[...picked].join(", ");
  sheet({title:label,left:"Cancel",right:"Done",body:`<div class="section" style="margin-top:12px">${sug.length?`<p class="foot" style="padding-top:0">✦ From your ${from}</p>`:""}<div class="pf-chips" id="pfChips"></div>
      <div class="list" id="pfInRow" style="padding:0 16px" ${type==="one"&&!choices.length?"":"hidden"}><input class="inp" id="pfIn" placeholder="${type==="one"?"e.g. BOS":"Type and tap return"}" autocomplete="off" enterkeyhint="done"></div></div>${clearBtn}`,
    onOpen:(el,close)=>{draw(el);bindClear(el,close);const inp=el.querySelector("#pfIn");inp.onkeydown=e=>{if(e.key==="Enter"&&inp.value.trim()){e.preventDefault();const x=inp.value.trim().slice(0,40);
        if(!choices.includes(x))choices.push(x);if(type==="one")picked=new Set([x.toUpperCase()===x||x.length<=4?x.toUpperCase():x]);else picked.add(x);inp.value="";draw(el);}};},
    onRight:async el=>{const inp=el.querySelector("#pfIn");if(inp.value.trim()){const x=inp.value.trim().slice(0,40);if(type==="one")picked=new Set([x.length<=4?x.toUpperCase():x]);else picked.add(x);}
      return await saveIt(value());}});}
/* ---------- Food: what you love, what you skip, what you can't have. A 1-minute card quiz fills it in; Yolkee never
   suggests what you're allergic to. ---------- */
const FQ_ALLERGY=[["Peanuts","🥜"],["Tree nuts","🌰"],["Shellfish","🦐"],["Fish","🐟"],["Eggs","🥚"],["Milk","🥛"],["Gluten","🍞"],["Soy","🫘"],["Sesame","🥯"]];
const FQ_DIET=[["Everything","🍽️"],["Vegetarian","🥗"],["Vegan","🌱"],["Pescatarian","🐟"],["Halal","🌙"],["Kosher","✡️"],["No pork","🐷"]];
const FQ_FOODS=[["Cilantro","🌿","#2fbf71","#a8e6a1"],["Mushrooms","🍄","#e67e22","#ffd29a"],["Olives","🫒","#5b8c2a","#cfe6a0"],["Raw fish","🍣","#ff6b81","#ffd1d9"],
  ["Blue cheese","🧀","#e6b800","#fff1a6"],["Coconut","🥥","#8d6e63","#efdcd5"],["Eggplant","🍆","#8e44ad","#e3c6f2"],["Onions","🧅","#c0763a","#f6d9bf"]];
const FQ_SPICE=[["Mild","🙂"],["Medium","😋"],["Hot","🥵"]];
const FQ_CUISINE=[["Chinese","🥟"],["Japanese","🍱"],["Korean","🍲"],["Thai","🍜"],["Indian","🍛"],["Italian","🍝"],["Mexican","🌮"],["American","🍔"],["Mediterranean","🥙"]];
/* One card at a time, tap to answer: the same quiz for Shopping and Travel. Steps: one (tap = next), multi (pick a few, Next),
   size groups. Your history's suggestions come first, marked ✦. The last card shows the profile; Save makes it your preferences. */
function cardQuiz({steps,save,done}){
  const A={};steps.forEach(st=>A[st.key]=st.type==="one"?(st.val||""):new Set(st.val||[]));
  let i=0,el=null;const N=steps.length;
  const tiles=(st)=>`<div class="fq-tiles ${st.small?"sm":""}">${(st.optsFn?st.optsFn(A):st.opts).map(o=>{const [n,e]=Array.isArray(o)?o:[o,""];const on=st.type==="one"?A[st.key]===n:A[st.key].has(n);
      return `<button class="fq-tile ${on?"on":""} ${e?"":"txt"}" data-v="${esc(n)}">${e?`<span>${e}</span>`:""}<b>${(st.sug||[]).includes(n)?"✦ ":""}${esc(n)}</b></button>`;}).join("")}</div>`;
  const draw=dir=>{const box=el.querySelector(".fq-stage");
    if(i<N){const st=steps[i];
      box.innerHTML=`<div class="fq-card" style="--a:${st.c[0]};--b:${st.c[1]}"><div class="fq-q"><span class="fq-big">${st.e}</span><h2>${esc(st.q)}</h2>${st.sub?`<p>${esc(st.sub)}</p>`:""}</div>
        ${tiles(st)}${st.other?`<div class="fq-other"><input class="inp" id="fqO" placeholder="${esc(st.other)}" autocomplete="off" enterkeyhint="done"></div>`:""}
        <div class="fq-row">${st.type!=="one"||st.other?`<button class="fq-ghost" data-skip>Skip</button><button class="fq-next" data-next>Next</button>`:`<button class="fq-ghost wide" data-skip>Skip</button>`}</div></div>`;}
    else{const rows=steps.map(st=>{const v=st.type==="one"?A[st.key]:[...A[st.key]].join(", ");return v?`<div><small>${esc(st.label||st.q)}</small><p>${(st.type==="one"?[v]:[...A[st.key]]).map(x=>`<i>${esc(x)}</i>`).join("")}</p></div>`:"";}).join("");
      box.innerHTML=`<div class="fq-card fq-result" style="--a:#ff9f0a;--b:#fff0d6"><div class="fq-q"><span class="fq-big">${yolkee(72,"happy")}</span><h2>Here's you</h2><p>${esc(name())} will shop and book this way</p></div>
        <div class="fq-sum">${rows||`<p style="text-align:center;color:#666">Nothing picked yet.</p>`}</div><div class="fq-row"><button class="fq-ghost" data-again>Start Over</button><button class="fq-next" data-save>Save</button></div></div>`;}
    box.classList.remove("in-l","in-r");void box.offsetWidth;box.classList.add(dir<0?"in-r":"in-l");
    el.querySelector(".fq-top").innerHTML=`<div class="fq-bar"><i style="width:${Math.round(i/N*100)}%"></i></div>`+(i?`<button class="fq-back" data-back>‹</button>`:"");bind();};
  const next=()=>{const st=steps[i],o=el.querySelector("#fqO");if(st&&o&&o.value.trim()){o.value.split(/[,;]/).map(x=>x.trim()).filter(Boolean).forEach(x=>st.type==="one"?A[st.key]=x:A[st.key].add(x));}
    i=Math.min(N,i+1);draw(1);}, back=()=>{i=Math.max(0,i-1);draw(-1);};
  const bind=()=>{const st=steps[i];el.querySelector("[data-back]")?.addEventListener("click",back);
    el.querySelectorAll(".fq-tile").forEach(b=>b.onclick=()=>{const v=b.dataset.v;try{navigator.vibrate?.(6);}catch{}
      if(st.type==="one"){A[st.key]=v;el.querySelectorAll(".fq-tile").forEach(x=>x.classList.toggle("on",x===b));if(!st.other)setTimeout(next,200);return;}
      A[st.key].has(v)?A[st.key].delete(v):A[st.key].add(v);b.classList.toggle("on");});
    el.querySelector("[data-next]")?.addEventListener("click",next);el.querySelector("[data-skip]")?.addEventListener("click",next);
    const o=el.querySelector("#fqO");if(o)o.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();next();}};
    el.querySelector("[data-again]")?.addEventListener("click",()=>{i=0;draw(-1);});
    el.querySelector("[data-save]")?.addEventListener("click",async e=>{e.target.disabled=true;
      try{await save(A);el.closest(".sheet")?.querySelector(".navbtn.l")?.click();confetti();toast("Saved",true);done?.();}
      catch(err){e.target.disabled=false;toast(err.message);}});};
  sheet({title:"",left:"Close",body:`<div class="fq"><div class="fq-top"></div><div class="fq-stage"></div></div>`,onOpen:sh=>{el=sh;sh.classList.add("fq-sheet");draw(1);}});
}
const uniq=(...L)=>[...new Set(L.flat().filter(Boolean))];
// Brands you'd likely also like: only the same kind of thing (clothes next to clothes, shoes next to shoes)
const SIMILAR={Uniqlo:["Muji","Gap","Everlane"],Muji:["Uniqlo","COS"],Zara:["H&M","Mango","COS"],"H&M":["Zara","Uniqlo"],Gap:["Old Navy","Uniqlo","J.Crew"],
  Everlane:["COS","Quince","Uniqlo"],Patagonia:["Arc'teryx","The North Face","Columbia"],"Arc'teryx":["Patagonia","Salomon"],"The North Face":["Patagonia","Columbia"],
  Lululemon:["Alo Yoga","Vuori","Athleta"],"Alo Yoga":["Lululemon","Vuori"],Vuori:["Lululemon","Rhone"],"J.Crew":["Banana Republic","Madewell"],Madewell:["J.Crew","Levi's"],
  Nike:["Adidas","New Balance","On"],Adidas:["Nike","Puma"],"New Balance":["Hoka","Asics","Nike"],Hoka:["On","Brooks","New Balance"],On:["Hoka","Allbirds"],
  Allbirds:["Rothy's","Veja"],Vans:["Converse","Veja"],Converse:["Vans","Veja"]};
const alike=L=>uniq(L,...L.map(b=>SIMILAR[b]||[]));
const SHOE_B=["Nike","Adidas","New Balance","Hoka","On","Allbirds","Vans","Converse","Birkenstock","Dr. Martens"];
function shopQuiz(d){const P=d.prefs||{},sg=d.suggest||{};
  const sz={};String(P.sizes||"").split(/\s*·\s*/).forEach(x=>{const m=x.match(/^(\w+)\s+(.+)$/);if(m)sz[m[1]]=m[2];});
  cardQuiz({steps:[
    {key:"tops",label:"Tops",q:"Your top size?",e:"👕",c:["#0a84ff","#d6e9ff"],type:"one",opts:["XS","S","M","L","XL","XXL"],val:sz.Tops},
    {key:"pants",label:"Pants",q:"Pants waist?",e:"👖",c:["#5856d6","#e0dfff"],type:"one",opts:["26","28","30","32","34","36","38"],val:sz.Pants},
    {key:"shoes",label:"Shoes",q:"Shoe size (US)?",e:"👟",c:["#ff9f0a","#ffe7c2"],type:"one",opts:["5","6","7","8","9","10","11","12","13"],val:sz.Shoes,small:true},
    {key:"brands",label:"Clothing brands",q:"Clothes you usually buy?",sub:(sg.brands||[]).length?"✦ from your orders, and ones like them":"Pick a few",e:"🏷️",c:["#ff375f","#ffd6df"],type:"multi",
      opts:(sg.brands||[]).length?uniq(alike(sg.brands),["Uniqlo","Zara","Patagonia","Lululemon"]).slice(0,12):["Uniqlo","Zara","H&M","Patagonia","Lululemon","Everlane","J.Crew","Muji","Gap","Arc'teryx"],sug:sg.brands||[],val:(P.brands||[]).filter(b=>!SHOE_B.includes(b)),other:"Another brand"},
    {key:"shoebrands",label:"Shoe brands",q:"Shoes you love?",e:"👟",c:["#34c759","#d5f5dd"],type:"multi",opts:SHOE_B,val:(P.brands||[]).filter(b=>SHOE_B.includes(b)),other:"Another brand"},
    {key:"interests",label:"Shops for",q:"What do you buy online?",e:"🛍️",c:["#bf5af2","#efd9ff"],type:"multi",opts:[["Groceries","🛒"],["Clothes","👗"],["Shoes","👟"],["Electronics","💻"],["Home","🏠"],["Beauty","💄"],["Books","📚"],["Sports","⚽"],["Pets","🐶"]],val:P.interests||[]},
    {key:"stores",label:"Stores",q:"Where do you like to shop?",e:"🏬",c:["#30b0c7","#d3f1f6"],type:"multi",opts:uniq(sg.stores||[],["Amazon","Target","Costco","Walmart","Trader Joe's","Whole Foods","Best Buy","IKEA","Sephora"]),sug:sg.stores||[],val:P.stores||[],other:"Another store"},
    {key:"budget",label:"Budget",q:"When you shop, you go for…",e:"💸",c:["#ffcc00","#fff4c2"],type:"one",opts:[["Best value","💰"],["Balanced","⚖️"],["Premium","✨"]],val:P.budget},
    {key:"notes",label:"What matters",q:"What matters most?",e:"⭐",c:["#ff9500","#ffe5c7"],type:"multi",opts:[["Fast shipping","🚚"],["Free returns","↩️"],["Lowest price","🏷️"],["Quality","⭐"],["Eco-friendly","🌱"],["Ask before $100+","✋"]],val:String(P.notes||"").split(/,\s*/).filter(Boolean)},
  ],save:A=>post("/api/prefs/shopping",{sizes:[["Tops",A.tops],["Pants",A.pants],["Shoes",A.shoes]].filter(x=>x[1]).map(x=>x.join(" ")).join(" · "),
      brands:uniq([...A.brands],[...A.shoebrands]),interests:[...A.interests],stores:[...A.stores],budget:A.budget,notes:[...A.notes].join(", "),quiz:true}),done:()=>loadShopping()});}
function travelQuiz(d){const P=d.prefs||{},sg=d.suggest||{};
  cardQuiz({steps:[
    {key:"home_airport",label:"Home airport",q:"Your home airport?",sub:(sg.home_airport||[]).length?"✦ from your trips and where you are":"",e:"🛫",c:["#0a84ff","#d6e9ff"],type:"one",opts:uniq(sg.home_airport||[],P.home_airport?[P.home_airport]:[]),sug:sg.home_airport||[],val:P.home_airport,other:"Airport code, e.g. BOS"},
    {key:"seat",label:"Seat",q:"Window or aisle?",e:"💺",c:["#5856d6","#e0dfff"],type:"one",opts:[["Window","🪟"],["Aisle","🚶"],["No preference","🤷"]],val:P.seat},
    {key:"cabin",label:"Cabin",q:"How do you usually fly?",e:"✈️",c:["#30b0c7","#d3f1f6"],type:"one",opts:[["Economy","🙂"],["Premium Economy","😊"],["Business","🥂"],["First","👑"]],val:P.cabin,sug:sg.cabin||[]},
    {key:"airlines",label:"Airlines",q:"Airlines you like?",e:"🛩️",c:["#ff375f","#ffd6df"],type:"multi",opts:uniq(sg.airlines||[],["Delta","United","American","JetBlue","Southwest","Alaska"]),sug:sg.airlines||[],val:P.airlines||[],other:"Another airline"},
    {key:"hotels",label:"Stays",q:"Where do you like to stay?",e:"🏨",c:["#34c759","#d5f5dd"],type:"multi",opts:uniq(sg.hotels||[],[["Marriott","🏨"],["Hilton","🏨"],["Hyatt","🏨"],["IHG","🏨"],["Boutique hotels","✨"],["Airbnb","🏡"],["Resorts","🌴"]].map(x=>x[0])),sug:sg.hotels||[],val:P.hotels||[]},
    {key:"notes",label:"Trip style",q:"Your travel style?",e:"🧳",c:["#ff9f0a","#ffe7c2"],type:"multi",opts:[["Nonstop only","➡️"],["No red-eyes","🌙"],["Carry-on only","🎒"],["Early check-in","⏰"],["Quiet room","🤫"],["Lounge access","🛋️"]],val:String(P.notes||"").split(/,\s*/).filter(Boolean)},
    {key:"loyalty",label:"Programs",q:"Loyalty programs?",e:"💳",c:["#bf5af2","#efd9ff"],type:"multi",opts:uniq(sg.loyalty||[],["Delta SkyMiles","United MileagePlus","American AAdvantage","Marriott Bonvoy","Hilton Honors","World of Hyatt"]),sug:sg.loyalty||[],val:String(P.loyalty||"").split(/,\s*/).filter(Boolean)},
  ],save:A=>post("/api/prefs/travel",{home_airport:A.home_airport,seat:A.seat,cabin:A.cabin,airlines:[...A.airlines],hotels:[...A.hotels],notes:[...A.notes].join(", "),loyalty:[...A.loyalty].join(", "),quiz:true}),
    done:()=>loadTravel()});}
// News: what you follow, whose reporting you trust (only sources for the topics you picked), how deep, which language
const NEWS_TOPICS=[["World","🌍"],["Politics","🏛️"],["Tech","💻"],["AI","🤖"],["Science","🔬"],["Health","🩺"],["Biotech","🧬"],["Business","💼"],["Markets","📈"],["Climate","🌱"],["Sports","⚽"],["Culture","🎬"],["Food","🍜"],["Travel","✈️"]];
const NEWS_SRC=[["The New York Times","https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",["World","Politics"]],["BBC News","https://feeds.bbci.co.uk/news/rss.xml",["World"]],
  ["NPR","https://feeds.npr.org/1001/rss.xml",["World","Politics"]],["The Guardian","https://www.theguardian.com/world/rss",["World","Politics","Climate"]],["The Economist","https://www.economist.com/latest/rss.xml",["World","Business","Markets"]],
  ["The Verge","https://www.theverge.com/rss/index.xml",["Tech","Culture"]],["TechCrunch","https://techcrunch.com/feed/",["Tech","Business","AI"]],["Hacker News","https://news.ycombinator.com/rss",["Tech","AI"]],
  ["MIT Technology Review","https://www.technologyreview.com/feed/",["AI","Tech","Science"]],["Nature","https://www.nature.com/nature.rss",["Science","Biotech","Health"]],["Science","https://www.science.org/rss/news_current.xml",["Science","Health"]],
  ["STAT News","https://www.statnews.com/feed/",["Health","Biotech"]],["Endpoints News","https://endpts.com/feed/",["Biotech"]],["Fierce Biotech","https://www.fiercebiotech.com/rss/xml",["Biotech","Business"]],
  ["CNBC","https://www.cnbc.com/id/100003114/device/rss/rss.html",["Markets","Business"]],["Inside Climate News","https://insideclimatenews.org/feed/",["Climate"]],["ESPN","https://www.espn.com/espn/rss/news",["Sports"]],
  ["Variety","https://variety.com/feed/",["Culture"]],["Eater","https://www.eater.com/rss/index.xml",["Food"]],["Condé Nast Traveler","https://www.cntraveler.com/feed/rss",["Travel"]],["BBC Chinese","https://feeds.bbci.co.uk/zhongwen/simp/rss.xml",["World"]]];
function newsQuiz(prefs){const P=prefs||{};
  cardQuiz({steps:[
    {key:"topics",label:"Follows",q:"What do you want to know about?",sub:"Pick a few",e:"🗞️",c:["#ff9f0a","#ffe7c2"],type:"multi",opts:NEWS_TOPICS,val:P.topics||[]},
    {key:"depth",label:"Style",q:"How do you like it?",e:"📰",c:["#5856d6","#e0dfff"],type:"one",opts:[["Headlines","⚡"],["Short summaries","📝"],["Deep dives","📚"]],val:P.depth},
    {key:"lang",label:"Language",q:"In which language?",e:"🌐",c:["#34c759","#d5f5dd"],type:"one",opts:[["English","🇺🇸"],["Chinese","🇨🇳"],["Both","🌏"]],val:P.lang==="\u4e2d\u6587"?"Chinese":P.lang},
    {key:"when",label:"When",q:"When should your news come?",sub:"I'll let you know when it's ready",e:"⏰",c:["#ff375f","#ffd9e0"],type:"one",opts:[["Morning","🌅"],["Morning & evening","🌗"],["Three times a day","🕒"],["Only when I open it","📖"]],val:P.when||"Morning"},
  ],save:async A=>{const topics=[...A.topics];
      await post("/api/prefs/news",{topics,depth:A.depth,lang:A.lang,quiz:true});
      const w=NEWS_WHEN.find(x=>x[0]===A.when);if(w)post("/api/briefing/times",{times:w[1]?w[1].split(","):[]}).catch(()=>{});
      if(topics.length)post("/api/briefing/topics",{topics,build:true}).catch(()=>{});},      // Yolkee researches exactly these
    done:()=>loadNews(true)});}
// Food, Shopping, Travel: the quiz rides in the page's title card, one line and a Start (or Retake) button
const titleQuiz=(id,done,title)=>`<button class="lg-quiz" id="${id}"><span>${done?"Update your answers":title}</span><em>${done?"Retake":"Start"}</em></button>`;
const quizHero=(id,done,title,sub,emoji,grad)=>`<button class="fq-hero ${done?"done":""}" id="${id}" ${grad?`style="background:${grad}"`:""}><span class="fq-em">${emoji}</span><b>${done?"Update your answers":title}</b><small>${done?"A few cards, any time":sub}</small><em>${done?"Retake":"Start"}</em></button>`;
let FOODV=null;
async function loadFood(){
  if(location.hash.startsWith("#/food/calories"))return loadCalories();
  const el=$("#v-food");
  let d; try{d=await api("/api/food");}catch(e){el.innerHTML=`<div class="large">Food</div>${failHTML(e)}`;failBind(el,()=>loadFood());return;}
  if(tab()!=="food")return; FOODV=d; const P=d.prefs||{}, done=!!P.quiz_at, al=P.allergies||[];
  el.innerHTML=`<div class="large">Food${titleQuiz("fqGo",done,"What do you love to eat?")}</div>
    ${prefsCard("food",P,{},{})}
    ${al.length?`<div class="fq-allergy">${I('<path d="M12 3l9 16H3z"/><path d="M12 10v4M12 17h.01"/>')}<span><b>Allergic to ${esc(al.join(", "))}</b><small>${esc(name())} will never suggest these.</small></span></div>`:""}
    <div class="nb-acts"><button class="nb-act" id="fdLog"><span class="nb-ai" style="background:#ff9f0a">${I('<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>')}</span><span><b>Log a Meal</b></span></button>
      <button class="nb-act" id="fdPlan"><span class="nb-ai" style="background:#5e5ce6">${I(AA_SPARK)}</span><span><b>Plan Meals</b></span></button></div>
    ${foodToday(d.meals)}
    ${(d.apps||[]).length?`<div class="section" id="fdApps">${secH("Order With")}<div class="list">${d.apps.map(a=>`<button class="row tap" data-fdapp="${esc(a.id)}">${siteBadge(a.site,30,a.name)}
        <span class="txt"><b>${esc(a.name)}</b><small>${esc(a.what)}</small></span><span class="row-more" role="button" aria-label="More">···</span></button>`).join("")}</div></div>`:""}
    <div style="height:28px"></div>`;
  el.querySelectorAll("[data-fdapp]").forEach(b=>b.onclick=e=>{const ap=(d.apps||[]).find(a=>a.id===b.dataset.fdapp);
    if(e.target.closest(".row-more"))foodAppSheet(ap);else appChat(ap,"food");});
  bindPrefs(el,"food",P,{},()=>loadFood());
  $("#fqGo").onclick=()=>foodQuiz();
  $("#fdLog").onclick=()=>quickMeal();
  $("#fdPlan").onclick=async()=>{try{const j=await post("/api/health/meals/plan",{});nav("#/chat/"+j.chat);}catch(e){toast(e.message);}};
  const ns=$("#ntAsk");if(ns)ns.onclick=e=>{e.stopPropagation();askChat(ns.dataset.p,ns.textContent);};
  const nc=$("#ntCal");if(nc)nc.onclick=()=>{KC.day=null;nav("#/food/calories");};
}
// a food app your AI searches directly (preset.py): what it does, use it, or remove it (it won't come back by itself)
function foodAppSheet(a){if(!a)return;
  actionSheet({message:`${a.name} · ${a.about}`,actions:[
    {label:`Search ${a.what||a.name}`,fn:()=>{S.compOpen=true;compSync();input.value=`With ${a.name}, find `;setTimeout(()=>{input.focus();input.setSelectionRange(input.value.length,input.value.length);},30);}},
    {label:"Remove",style:"destructive",fn:async()=>{try{await post(`/api/connectors/${encodeURIComponent(a.id)}/disconnect`,{});memDrop("/api/connectors");loadFood();}catch(e){toast(e.message);}}},
    {label:"Cancel",style:"cancel"}]});
}
/* ---------- Calories: tap the Food card. Any day's meals (fix a number, add one you forgot, a photo from earlier), a daily
   goal, and once you've logged a few days, a chart of how it's going. ---------- */
const KC={day:null,range:30};
const isoDay=d=>{const x=new Date(d);return `${x.getFullYear()}-${String(x.getMonth()+1).padStart(2,"0")}-${String(x.getDate()).padStart(2,"0")}`;};
const dayName=k=>{const t=isoDay(Date.now()),y=isoDay(Date.now()-864e5);return k===t?"Today":k===y?"Yesterday":new Date(k+"T12:00").toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"});};
const KIND_AT={Breakfast:"08:00",Lunch:"12:30",Snack:"15:30",Dinner:"19:00"};
function calChart(h,goal,range){
  const pts=h.slice(-range), n=pts.length, W=340, H=150, pad=4;
  const mx=Math.max(goal||0,...pts.map(p=>p.kcal||0))*1.12||1, bw=(W-pad*2)/n;
  const y=v=>H-(v/mx)*H, logged=pts.filter(p=>p.kcal), avg=logged.length?Math.round(logged.reduce((a,p)=>a+p.kcal,0)/logged.length):0;
  const bars=pts.map((p,i)=>{if(!p.kcal)return "";const over=goal&&p.kcal>goal;
    return `<rect data-cday="${p.day}" x="${(pad+i*bw+bw*.15).toFixed(1)}" y="${y(p.kcal).toFixed(1)}" width="${Math.max(1.5,bw*.7).toFixed(1)}" height="${(H-y(p.kcal)).toFixed(1)}" rx="${Math.min(3,bw*.3).toFixed(1)}" fill="${over?"#ff9f0a":"#34c759"}" opacity="${p.day===KC.day?1:.85}"/>`;}).join("");
  const gl=goal?`<line x1="0" x2="${W}" y1="${y(goal).toFixed(1)}" y2="${y(goal).toFixed(1)}" stroke="var(--label2)" stroke-dasharray="4 4" stroke-width="1"/>`:"";
  return `<div class="cal-avg"><b>${avg.toLocaleString()}</b> kcal a day on average${goal?` · goal ${goal.toLocaleString()}`:""}</div>
    <svg class="cal-ch" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${gl}${bars}</svg>
    <div class="cal-ax"><span>${esc(dayName(pts[0].day))}</span><span>${esc(dayName(pts[n-1].day))}</span></div>`;}
async function loadCalories(){
  const el=$("#v-food");KC.day=KC.day||isoDay(Date.now());let d;
  try{d=await api("/api/health/calories?day="+KC.day);}catch(e){el.innerHTML=`<div class="large">Calories</div>${failHTML(e)}`;failBind(el,()=>loadCalories());return;}
  if(location.hash!=="#/food/calories")return;
  const t=d.totals||{}, g=d.goal, today=KC.day===isoDay(Date.now()), k=Math.round(t.kcal||0), left=g?g-k:0;
  const logged=(d.history||[]).filter(p=>p.kcal).length, wait=d.meals.some(m=>!m.estimated);
  const row=m=>`<button class="row tap" data-cmeal="${m.id}"><span class="txt"><b style="font-weight:500">${esc(m.text||(m.estimated?m.kind:"Reading your photo…"))}</b>
      <small>${esc(m.kind)} · ${new Date(m.at*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})}${m.edited?" · edited":""}</small></span>
      <span class="val">${m.estimated?(m.kcal!=null?`${m.kcal.toLocaleString()} kcal`:"—"):"…"}</span>${CHEV}</button>`;
  el.innerHTML=`<div class="dv-head"><button class="navbtn" id="calBack">‹ Food</button></div><div class="large">Calories</div>
    <div class="cal-day"><button class="navbtn" id="calPrev" aria-label="Day before">‹</button><b>${esc(dayName(KC.day))}</b><button class="navbtn" id="calNext" aria-label="Next day" ${today?"disabled":""}>›</button></div>
    <div class="nt-card" style="margin-top:6px"><div class="nt-top"><b>${k.toLocaleString()}</b><small>${g?`of ${g.toLocaleString()} kcal`:"kcal"}</small>
      ${g?`<em style="color:${left<0?"#ff9f0a":"var(--label2)"}">${left<0?`${(-left).toLocaleString()} over`:`${left.toLocaleString()} left`}</em>`:""}</div>
      ${g?`<div class="cal-bar"><i style="width:${Math.min(100,Math.round(k/g*100))}%;background:${left<0?"#ff9f0a":"#34c759"}"></i></div>`:""}
      <div class="cal-mac"><span><b>${Math.round(t.protein||0)} g</b> protein</span><span><b>${Math.round(t.carbs||0)} g</b> carbs</span><span><b>${Math.round(t.fat||0)} g</b> fat</span></div></div>
    <div class="section"><div class="list">${d.meals.length?d.meals.map(row).join(""):`<div class="empty">Nothing logged ${today?"today":"this day"}.</div>`}</div>
      <div class="cal-add"><button class="pill-btn fill" id="calPhoto">Add Photo</button><button class="pill-btn" id="calType">Type It</button></div></div>
    ${logged>=3?`<div class="section"><div class="seg" style="margin:0 16px 10px">${[[7,"Week"],[30,"Month"],[90,"3 Months"]].map(([n,l])=>`<button data-crange="${n}" class="${KC.range===n?"on":""}">${l}</button>`).join("")}</div>
      <div class="cal-box">${calChart(d.history,g,KC.range)}</div></div>`:logged?`<div class="section"><div class="cal-box cal-wait">Log ${3-logged} more day${3-logged>1?"s":""} to see your chart</div></div>`:""}
    <div class="section"><div class="list"><button class="row tap" id="calGoal"><span class="txt"><b style="font-weight:400">Daily Goal</b></span><span class="val">${g?`${g.toLocaleString()} kcal`:"Not set"}</span>${CHEV}</button></div></div>
    <div style="height:28px"></div>`;
  const go=n=>{const x=new Date(KC.day+"T12:00");x.setDate(x.getDate()+n);const k2=isoDay(x);if(k2>isoDay(Date.now()))return;KC.day=k2;loadCalories();};
  $("#calBack").onclick=()=>{KC.day=null;nav("#/food");};$("#calPrev").onclick=()=>go(-1);$("#calNext").onclick=()=>go(1);
  el.querySelectorAll("[data-crange]").forEach(b=>b.onclick=()=>{KC.range=+b.dataset.crange;loadCalories();});
  el.querySelectorAll("[data-cday]").forEach(r=>r.addEventListener("click",()=>{KC.day=r.dataset.cday;loadCalories();}));
  el.querySelectorAll("[data-cmeal]").forEach(b=>b.onclick=()=>calEdit(d.meals.find(m=>m.id===b.dataset.cmeal)));
  $("#calGoal").onclick=()=>calGoal(g);
  $("#calType").onclick=()=>calType();
  $("#calPhoto").onclick=()=>calPhoto();
  clearTimeout(KC.poll);if(wait)KC.poll=setTimeout(()=>{if(location.hash==="#/food/calories")loadCalories();},4000);   // Yolkee is still reading one
}
const kindChips=(cur,attr="ck")=>`<div class="choices" style="padding:0 16px">${["Breakfast","Lunch","Dinner","Snack"].map(k=>`<button class="choice ${k===cur?"on":""}" data-${attr}="${k}">${k}</button>`).join("")}</div>`;
function bindKinds(sh,get,set){sh.querySelectorAll("[data-ck]").forEach(b=>b.onclick=()=>{set(b.dataset.ck);sh.querySelectorAll("[data-ck]").forEach(x=>x.classList.toggle("on",x.dataset.ck===get()));});}
const whenFor=(kind)=>{const now=new Date();if(KC.day===isoDay(now)&&mealOf(now.getHours())===kind)return "";return `${KC.day}T${KIND_AT[kind]||"12:00"}`;};
function calEdit(m){if(!m)return;let kind=m.kind;
  const f=(id,l,v,u)=>`<label class="cal-f"><span>${l}</span><input id="${id}" inputmode="numeric" value="${v??""}" placeholder="—"><em>${u}</em></label>`;
  sheet({title:"Edit Meal",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list"><div class="row"><input id="ceName" class="cal-name" value="${esc(m.text||"")}" placeholder="What was it?"></div></div>
      <div style="margin:12px 0">${kindChips(kind)}</div>
      <div class="list">${f("ceK","Calories",m.kcal,"kcal")}${f("ceP","Protein",m.protein,"g")}${f("ceC","Carbs",m.carbs,"g")}${f("ceF","Fat",m.fat,"g")}</div>
      <div class="list" style="margin-top:12px"><button class="row tap" id="ceDel"><span class="txt"><b style="color:var(--red);font-weight:400">Delete Meal</b></span></button></div></div>`,
    onOpen:(sh,close)=>{bindKinds(sh,()=>kind,v=>kind=v);
      sh.querySelector("#ceDel").onclick=()=>actionSheet({title:"Delete this meal?",actions:[{label:"Delete",style:"destructive",fn:async()=>{try{await del("/api/health/meals/"+m.id);close();loadCalories();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});},
    onRight:async sh=>{const v=id=>sh.querySelector("#"+id).value.trim();
      try{await post(`/api/health/meals/${m.id}/edit`,{text:v("ceName"),kind,kcal:v("ceK"),protein:v("ceP"),carbs:v("ceC"),fat:v("ceF")});loadCalories();}catch(e){toast(e.message);return false;}}});}
function calGoal(g){
  sheet({title:"Daily Goal",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list"><label class="cal-f"><span>Calories a day</span><input id="cgK" inputmode="numeric" value="${g||""}" placeholder="2000"><em>kcal</em></label></div>
      ${g?`<div class="list" style="margin-top:12px"><button class="row tap" id="cgOff"><span class="txt"><b style="color:var(--red);font-weight:400">No Goal</b></span></button></div>`:""}</div>`,
    onOpen:(sh,close)=>{setTimeout(()=>sh.querySelector("#cgK").focus(),80);const o=sh.querySelector("#cgOff");if(o)o.onclick=async()=>{try{await post("/api/health/calories/goal",{kcal:""});close();loadCalories();}catch(e){toast(e.message);}};},
    onRight:async sh=>{try{await post("/api/health/calories/goal",{kcal:sh.querySelector("#cgK").value.trim()});toast("✓ Goal saved",true);loadCalories();}catch(e){toast(e.message);return false;}}});}
function calType(){let kind=KC.day===isoDay(Date.now())?mealOf(new Date().getHours()):"Lunch";
  sheet({title:dayName(KC.day),right:"Log",body:`<div class="section" style="margin-top:12px"><div class="list"><div class="row"><input id="ctT" class="cal-name" placeholder="e.g. chicken salad and a latte"></div></div>
      <div style="margin-top:12px">${kindChips(kind)}</div><p class="foot">${esc(name())} estimates calories. Edit anytime.</p></div>`,
    onOpen:sh=>{bindKinds(sh,()=>kind,v=>kind=v);setTimeout(()=>sh.querySelector("#ctT").focus(),80);},
    onRight:async sh=>{const t=sh.querySelector("#ctT").value.trim();if(!t){toast("Say what you ate");return false;}
      try{await post("/api/health/meals",{text:t,kind,when:whenFor(kind)});loadCalories();}catch(e){toast(e.message);return false;}}});}
function calPhoto(){   // a photo from your library, for the day you're looking at; it stays on this page while Yolkee reads it
  document.getElementById("mealPick")?.remove();
  const inp=document.createElement("input");inp.type="file";inp.accept="image/*";inp.id="mealPick";inp.hidden=true;document.body.appendChild(inp);
  inp.onchange=async()=>{const f=inp.files[0];inp.remove();if(!f)return;const taken=await photoTakenAt(f);
    let kind=taken&&isoDay(taken)===KC.day?mealOf(taken.getHours()):KC.day===isoDay(Date.now())?mealOf(new Date().getHours()):"Lunch";
    sheet({title:`${dayName(KC.day)} · Which Meal?`,right:"Log",body:`<div class="section" style="margin-top:12px">${kindChips(kind)}</div>`,
      onOpen:sh=>bindKinds(sh,()=>kind,v=>kind=v),
      onRight:async()=>{const when=taken&&isoDay(taken)===KC.day?`${KC.day}T${String(taken.getHours()).padStart(2,"0")}:${String(taken.getMinutes()).padStart(2,"0")}`:whenFor(kind);
        const small=await shrinkPhoto(f).catch(()=>null)||f;
        try{const r=await fetch("/api/health/meals",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","X-Kind":kind,"X-When":when,"X-Filename":encodeURIComponent("meal.jpg"),"Content-Type":small.type||"image/jpeg"},body:small});
          const j=await r.json();if(!r.ok)throw new Error(j.error||"Couldn't log it");toast(`Reading your photo…`,true);loadCalories();}catch(e){toast(e.message);return false;}}});};
  inp.click();}
function foodToday(m){   // what you ate today, in one card, and one thing Yolkee noticed (from the numbers, no waiting)
  m={today:[],totals:{},...(m||{})};const t=m.totals||{},n=m.today.length,h=new Date().getHours();
  const bar=(v,goal,c)=>`<i><span style="width:${Math.min(100,Math.round((v||0)/goal*100))}%;background:${c}"></span></i>`;
  let say="",act="",p="";
  if(!n)say=h<11?"Nothing yet today":"Nothing logged today";
  else if((t.protein||0)<(h<15?25:60)){say=`Low protein (${Math.round(t.protein||0)} g)`;act="Ideas";p="Give me 3 easy, high-protein ideas for my next meal that fit my food preferences and allergies.";}
  else if(h>=17&&n<3){say="Dinner next";act="Ideas";p="What should I have for dinner tonight? Fit my food preferences, allergies and what I already ate today.";}
  return `<div class="nt-card tap" id="ntCal"><div class="nt-top"><b>${Math.round(t.kcal||0)}</b><small>${m.goal?`of ${m.goal.toLocaleString()} kcal today`:"kcal today"}</small><em>${new Date().toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"})}</em></div>
    <div class="nt-mac"><div><b>${Math.round(t.protein||0)} g</b>Protein${bar(t.protein,90,"#ff9f0a")}</div><div><b>${Math.round(t.carbs||0)} g</b>Carbs${bar(t.carbs,250,"#30b0c7")}</div><div><b>${Math.round(t.fat||0)} g</b>Fat${bar(t.fat,70,"#bf5af2")}</div></div>
    ${n?`<div class="nt-meals">${m.today.map(x=>`<div><small>${esc(x.kind||"")}</small><span>${esc(x.text||(x.items||[]).slice(0,3).join(", ")||"Meal")}${x.kcal?` · ${Math.round(x.kcal)} kcal`:""}</span></div>`).join("")}</div>`:""}
    ${say?`<div class="nt-say"><span>${esc(say)}${act?`<button id="ntAsk" data-p="${esc(p)}">${esc(act)}</button>`:""}</span></div>`:""}</div>`;
}
function foodQuiz(){   // one card at a time: tap, it moves on. Allergies, how you eat, 8 foods (love / okay / no), spice, cuisines.
  const A={allergies:new Set(),diet:"",avoid:new Set(),loves:new Set(),spice:"",cuisines:new Set()};
  const steps=[{t:"allergy"},{t:"diet"},...FQ_FOODS.map(f=>({t:"food",f})),{t:"spice"},{t:"cuisine"},{t:"done"}];
  let i=0,el=null;
  const bar=()=>`<div class="fq-bar"><i style="width:${Math.round(i/(steps.length-1)*100)}%"></i></div>`;
  const tiles=(L,set,multi)=>`<div class="fq-tiles">${L.map(([n,e])=>`<button class="fq-tile ${(multi?set.has(n):set===n)?"on":""}" data-v="${esc(n)}"><span>${e}</span><b>${esc(n)}</b></button>`).join("")}</div>`;
  const draw=dir=>{const st=steps[i],box=el.querySelector(".fq-stage");let h="";
    if(st.t==="allergy")h=`<div class="fq-card" style="--a:#ff6b6b;--b:#ffd6d6"><div class="fq-q"><span class="fq-big">🚫</span><h2>Any food allergies?</h2><p>Pick all that apply</p></div>${tiles(FQ_ALLERGY,A.allergies,true)}
      <div class="fq-row"><button class="fq-ghost" data-none>None</button><button class="fq-next" data-next>Next</button></div></div>`;
    if(st.t==="diet")h=`<div class="fq-card" style="--a:#34c759;--b:#d5f5dd"><div class="fq-q"><span class="fq-big">🍽️</span><h2>How do you eat?</h2></div>${tiles(FQ_DIET,A.diet,false)}</div>`;
    if(st.t==="food"){const [n,e,a,b]=st.f;h=`<div class="fq-card fq-food" style="--a:${a};--b:${b}"><div class="fq-q"><span class="fq-hero-em">${e}</span><h2>${esc(n)}?</h2></div>
      <div class="fq-3"><button data-f="no"><span>🙅</span><b>No thanks</b></button><button data-f="ok"><span>👌</span><b>It's okay</b></button><button data-f="love"><span>😍</span><b>Love it</b></button></div></div>`;}
    if(st.t==="spice")h=`<div class="fq-card" style="--a:#ff3b30;--b:#ffd8cc"><div class="fq-q"><span class="fq-big">🌶️</span><h2>How spicy?</h2></div>${tiles(FQ_SPICE,A.spice,false)}</div>`;
    if(st.t==="cuisine")h=`<div class="fq-card" style="--a:#5e5ce6;--b:#e0dfff"><div class="fq-q"><span class="fq-big">🌏</span><h2>Favorite cuisines?</h2><p>Pick a few</p></div>${tiles(FQ_CUISINE,A.cuisines,true)}
      <div class="fq-row"><button class="fq-next" data-next>See my profile</button></div></div>`;
    if(st.t==="done"){const chip=(L,c)=>[...L].map(x=>`<i class="${c||""}">${esc(x)}</i>`).join("");
      h=`<div class="fq-card fq-result" style="--a:#ff9f0a;--b:#fff0d6"><div class="fq-q"><span class="fq-big">${yolkee(72,"happy")}</span><h2>Your food profile</h2></div>
        <div class="fq-sum">${A.allergies.size?`<div><small>Allergic to</small><p>${chip(A.allergies,"bad")}</p></div>`:""}${A.diet?`<div><small>Eats</small><p><i>${esc(A.diet)}</i></p></div>`:""}
        ${A.loves.size?`<div><small>Loves</small><p>${chip(A.loves,"good")}</p></div>`:""}${A.avoid.size?`<div><small>Skips</small><p>${chip(A.avoid)}</p></div>`:""}
        ${A.spice?`<div><small>Spice</small><p><i>${esc(A.spice)}</i></p></div>`:""}${A.cuisines.size?`<div><small>Cuisines</small><p>${chip(A.cuisines)}</p></div>`:""}</div>
        <div class="fq-row"><button class="fq-ghost" data-again>Start Over</button><button class="fq-next" data-save>Save</button></div></div>`;}
    box.innerHTML=h;box.classList.remove("in-l","in-r");void box.offsetWidth;box.classList.add(dir<0?"in-r":"in-l");el.querySelector(".fq-top").innerHTML=bar()+(i?`<button class="fq-back" data-back>‹</button>`:"");
    bind();};
  const next=()=>{i=Math.min(steps.length-1,i+1);draw(1);}, back=()=>{i=Math.max(0,i-1);draw(-1);};
  const bind=()=>{const st=steps[i];
    el.querySelector("[data-back]")?.addEventListener("click",back);
    el.querySelectorAll(".fq-tile").forEach(b=>b.onclick=()=>{const v=b.dataset.v;try{navigator.vibrate?.(6);}catch{}
      if(st.t==="allergy"){A.allergies.has(v)?A.allergies.delete(v):A.allergies.add(v);b.classList.toggle("on");return;}
      if(st.t==="cuisine"){A.cuisines.has(v)?A.cuisines.delete(v):A.cuisines.add(v);b.classList.toggle("on");return;}
      if(st.t==="diet")A.diet=v;if(st.t==="spice")A.spice=v;b.classList.add("on");setTimeout(next,220);});
    el.querySelectorAll("[data-f]").forEach(b=>b.onclick=()=>{const n=st.f[0],v=b.dataset.f;A.avoid.delete(n);A.loves.delete(n);
      if(v==="no")A.avoid.add(n);if(v==="love")A.loves.add(n);b.classList.add("on");try{navigator.vibrate?.(6);}catch{}setTimeout(next,200);});
    el.querySelector("[data-next]")?.addEventListener("click",next);
    el.querySelector("[data-none]")?.addEventListener("click",()=>{A.allergies.clear();next();});
    el.querySelector("[data-again]")?.addEventListener("click",()=>{i=0;["allergies","avoid","loves","cuisines"].forEach(k=>A[k].clear());A.diet=A.spice="";draw(-1);});
    el.querySelector("[data-save]")?.addEventListener("click",async e=>{e.target.disabled=true;
      try{await post("/api/prefs/food",{allergies:[...A.allergies],diet:A.diet,avoid:[...A.avoid],loves:[...A.loves],spice:A.spice,cuisines:[...A.cuisines],quiz:true});
        el.closest(".sheet")?.querySelector(".navbtn.l")?.click();confetti();
        toast(A.allergies.size?`Got it! I'll never suggest ${[...A.allergies].join(", ").toLowerCase()}.`:"Got it! I know what you like now.",true);loadFood();}
      catch(err){e.target.disabled=false;toast(err.message);}});};
  sheet({title:"",left:"Close",body:`<div class="fq"><div class="fq-top"></div><div class="fq-stage"></div></div>`,onOpen:sh=>{el=sh;sh.classList.add("fq-sheet");draw(1);}});
}
const monthOf=day=>new Date(day+"T12:00").toLocaleDateString("en-US",{month:"long",year:new Date(day+"T12:00").getFullYear()===new Date().getFullYear()?undefined:"numeric"});
const moneyFmt=(v,c="$")=>v==null?"":c+(Math.round(v*100)/100).toLocaleString("en-US",{minimumFractionDigits:v%1?2:0,maximumFractionDigits:2});
const storeBadge=n=>{const h=[...String(n||"?")].reduce((a,c)=>a+c.charCodeAt(0),0)%360;return badgeHTML(34,String(n||"?").trim().slice(0,1).toUpperCase(),`hsl(${h} 42% 48%)`,"");};
function openSource(x,who){if(/^\d+$/.test(x.id))return mailSheet(x.id);const m=String(x.id).match(/^sms(\d+)$/);if(m)return textSheet(who,"",null,m[1]);}
let SHOPV=null;
const PK_I='<path d="M3 7.5L12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5l9 4.5 9-4.5M12 12v9"/>';
/* ---------- Ask bar: every page starts with one line to Yolkee (type or dictate), plus a few one-tap ideas.
   o = {id, ph, line (what Yolkee noticed, optional), chips:[{label, sub, fn}], go(text)} ---------- */
const AA_SPARK='<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z"/>';
const AA_GLASS='<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>';
function aiAsk(o){AA_REG[o.id]=o;return `<div class="ai-ask" id="${o.id}">
  <form autocomplete="off" class="empty"><span class="aa-ic">${I(AA_SPARK)}</span><input name="q" placeholder="${esc(o.ph)}" enterkeyhint="go" autocapitalize="sentences">
  <button class="aa-go" type="submit" aria-label="Ask ${esc(name())}">${I('<path d="M12 19V5M5 12l7-7 7 7"/>')}</button></form>
  ${(o.chips||[]).length?`<div class="aa-chips">${o.chips.slice(0,4).map((c,i)=>`<button class="aa-chip" type="button" data-aa="${i}">${esc(c.label)}</button>`).join("")}</div>`:""}
  ${o.line?`<p class="aa-note">${o.line}${o.lineAct?`<button type="button" data-aal>${esc(o.lineAct.label)}</button>`:""}</p>`:""}</div>`;}
const AA_REG={};
// Search pages: what you type in the message field at the bottom filters the page right away; ↑ asks Yolkee.
const aaNorm=t=>String(t||"").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/\s+/g," ");
function aaFilter(v,q){
  if(!v)return;const top=v.querySelector(":scope > .large");
  if(v.id==="v-friends")return pplSearch(v,top,q);   // People: one clean list of everyone who matches
  const words=aaNorm(q).trim().split(" ").filter(Boolean);
  v.classList.toggle("aa-searching",!!words.length);
  const items=[...v.querySelectorAll(".list > .row, .list > .arow, .list > button, .list > .ed-sw, .sh-card, .br2-card, [data-sf]")].filter(x=>!x.closest(".ai-ask,.aa-more"));
  let n=0;items.forEach(x=>{const hit=!words.length||words.every(w=>aaNorm(x.textContent).includes(w));x.classList.toggle("aa-hide",!hit);if(hit)n++;});
  v.querySelectorAll(".section").forEach(sec=>{const its=items.filter(x=>sec.contains(x));if(its.length)sec.classList.toggle("aa-hide",!!words.length&&its.every(x=>x.classList.contains("aa-hide")));});
  if(AA_DEEP[v.id.slice(2)])return aaDeep(v,top,words.join(" "),n);
  aaNone(v,top,words.length&&!n);
}
function aaNone(v,top,show){let none=v.querySelector(":scope > .aa-none");
  if(show&&top){if(!none){none=document.createElement("p");none.className="aa-none";(v.querySelector(":scope > .aa-more")||top).after(none);}none.textContent=IS_PHONE?`No matches. Tap ↑ to ask ${name()}.`:`No matches. Press Enter to ask ${name()}.`;}else none?.remove();}
// Inbox, Notes, Finance and Health look further than the page, on the Mac: every email and text, every note,
// all transactions, every record. What's found sits right under the title, and opens like it does on the page.
const AA_DEEP={inbox:"Mail and messages",notes:"More in your notes",money:"Transactions",health:"Health records"};
const DP_MAIL='<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',DP_TEXT='<path d="M4 5h16v11H9l-5 4z"/>';
function aaDeep(v,top,q,n){
  const sc=v.id.slice(2),my=aaDeep.n=(aaDeep.n||0)+1;clearTimeout(aaDeep.t);
  let box=v.querySelector(":scope > .aa-more");
  if(q.length<2||!top){box?.remove();aaNone(v,top,!!q&&!n);return;}
  if(box&&box.dataset.q===q){aaNone(v,top,!n&&!box.querySelector(".row"));return;}   // already found for these words
  aaDeep.t=setTimeout(async()=>{let r;try{r=(await api(`/api/search?scope=${sc}&q=${encodeURIComponent(q)}`)).items||[];}catch{r=[];}
    if(my!==aaDeep.n)return;   // typed on: a newer search takes over
    if(sc==="notes")r=r.filter(x=>![...v.querySelectorAll("[data-nb]")].some(b=>b.dataset.nb===String(x.id)&&!b.closest(".aa-hide")));   // not twice
    box=v.querySelector(":scope > .aa-more");
    if(!r.length){box?.remove();aaNone(v,top,!n);return;}
    if(!box){box=document.createElement("div");box.className="section aa-more";top.after(box);}
    box.dataset.q=q;
    box.innerHTML=`<h3>${AA_DEEP[sc]}</h3><div class="list">${r.map((x,i)=>`<button class="row tap" data-dp="${i}">${sc==="inbox"?`<span class="dp-ic ${x.kind}">${I(x.kind==="text"?DP_TEXT:DP_MAIL)}</span>`:""}
      <span class="txt"><b>${esc(x.title||"")}</b><small>${esc(x.sub||"")}</small></span><span class="val">${x.amount!=null?(x.amount<0?usd(x.amount,true):usd(x.amount)):esc(String(x.when||"").replace(/\s+\d{1,2}:\d\d.*$/,""))}</span></button>`).join("")}</div>`;
    box.querySelectorAll("[data-dp]").forEach(b=>b.onclick=()=>{const x=r[+b.dataset.dp];
      if(x.kind==="email")mailSheet(x.id);else if(x.kind==="text")textSheet(x.title,x.handle,null,x.id);
      else if(x.kind==="note")noteDetail(x.id);else if(x.kind==="tx")txSheet(x.tx);
      else if(x.kind==="record"){const rec=(HR.records||[]).find(y=>y.id===x.id);if(rec)recordSheet(rec);}});
    aaNone(v,top,false);},250);
}
// the bottom field on a page: filters it as you type (search pages); sending tells Yolkee which page you asked from
function pageFilter(){document.querySelectorAll(".aa-searching,.pp-searching").forEach(v=>{if(v.id!=="v-"+tab())aaFilter(v,"");});
  if(AA_SEARCH.has(AA_TAB[tab()]))aaFilter($("#v-"+tab()),input.value);}
input.addEventListener("input",()=>{clearTimeout(pageFilter.t);pageFilter.t=setTimeout(pageFilter,120);});
// Tap the field on a page: the page fades into a chat with Yolkee, who asks what you'd like there.
// On search pages typing brings the page back, so you see what matches; ↑ still asks.
const PT_ASK={inbox:"Looking for an email, or is there something about your inbox I can help with?",
  calendar:"Want to add something, or see what's coming up?",notes:"Looking for a note, or want me to write something down?",
  health:"How are you feeling? Ask me anything about your health.",food:"What did you eat? Or ask me what to have next.",
  travel:"Thinking about a trip? Tell me where.",goals:"What would you like to work toward?",
  money:"Looking for a payment, or a question about your money?",friends:"Looking for someone, or want help with a message?",
  news:"Looking for a story, or curious about something in the news?",shopping:"What are you looking for? I'll help you pick.",
  dev:"What should change in Yolkee? A bug you found, or something new?",chats:"Looking for an old chat, or something new?"};
const PT={el:null,t:0,last:""};
function pageTalk(){const t=tab(),here=document.activeElement===input&&t!=="chat"&&t!=="group"&&!location.hash.startsWith("#/dev/");
  const on=here&&!(AA_SEARCH.has(AA_TAB[t])&&input.value.trim());
  if(!PT.el){PT.el=document.createElement("div");PT.el.id="pageTalk";PT.el.onclick=()=>input.blur();document.body.appendChild(PT.el);}
  if(here&&PT.last!==t){PT.last=t;clearTimeout(PT.t);   // a moment of typing, then the question
    PT.el.innerHTML=`<div class="they"><div class="bubble" style="padding:0"><div class="dots3"><i></i><i></i><i></i></div></div></div>`;
    PT.t=setTimeout(()=>{PT.el.innerHTML=`<div class="they"><div class="bubble">${esc(PT_ASK[t]||"Hi! What can I help you with?")}</div></div>`;},700);}
  if(!here)PT.last="";
  PT.el.classList.toggle("on",on);document.body.classList.toggle("pt-on",on);}
input.addEventListener("focus",pageTalk);input.addEventListener("input",pageTalk);
input.addEventListener("blur",()=>setTimeout(pageTalk,150));   // tapping ↑ or + doesn't flash it away
const pageAsk=(t,prompt)=>AA_PAGES[AA_TAB[t]]?.p(prompt)||"";
document.addEventListener("input",e=>{const f=e.target.closest?.(".ai-ask form");if(f)f.classList.toggle("empty",!e.target.value.trim());});
document.addEventListener("submit",e=>{const f=e.target.closest?.(".ai-ask form");if(!f)return;e.preventDefault();
  const o=AA_REG[f.parentElement.id],inp=f.querySelector("input"),t=inp.value.trim();if(!o||!t)return;inp.value="";f.classList.add("empty");inp.blur();o.go(t);});
document.addEventListener("focusin",e=>{const b=e.target.closest?.(".ai-ask");if(b){clearTimeout(b._t);b.classList.add("open");}});
document.addEventListener("focusout",e=>{const b=e.target.closest?.(".ai-ask");if(b)b._t=setTimeout(()=>b.classList.remove("open"),400);});
document.addEventListener("click",e=>{const l=e.target.closest?.(".ai-ask [data-aal]");if(l){const o=AA_REG[l.closest(".ai-ask").id];if(o&&o.lineAct)o.lineAct.fn();return;}const c=e.target.closest?.(".ai-ask [data-aa]");if(!c)return;const o=AA_REG[c.closest(".ai-ask").id];if(o)o.chips[+c.dataset.aa].fn();});
// What Yolkee is told when you ask from a page with the message field at the bottom
const AA_PAGES={
  inbox:{p:t=>`About my email and messages: ${t}. Use what's in my inbox (mail and texts). Draft replies when useful, but send nothing without my OK.`},
  calendar:{p:t=>`Calendar: "${t}". If it's something to add or change, do it on my calendar (ask me only if something important is unclear). Otherwise answer from my calendar.`},
  notes:{p:t=>`About my notes and meeting notes: ${t}. Use my notebook.`},
  health:{p:t=>`About my health: ${t}. Use my Apple Health numbers, records I allowed you to read, meals and what you know about me. Be clear and kind; say when I should talk to a doctor.`},
  food:{p:t=>`Food: "${t}". If it's something I ate, log it as a meal (estimate calories, protein, carbs, fat) and tell me in one line how today looks. Otherwise help, using my food preferences, allergies and recent meals.`},
  travel:{p:t=>`Travel: ${t}. Use my travel preferences, upcoming trips and calendar. If I'm planning, give 2–3 options that fit me. Book nothing without my OK.`},
  goals:{p:t=>`I want to: "${t}". Turn it into a goal that fits me (look at my calendar, health and routines), add it with reminders at times that work for me, and save a short plan of small steps.`},
  insurance:{p:t=>`About my health insurance: ${t}. Use my plan, cards and claims (read only). Change nothing and pay nothing without my OK.`},
  money:{p:t=>`About my money: ${t}. Use my transactions, bills and subscriptions. Change nothing and pay nothing without my OK.`},
  people:{p:t=>`About the people in my life: ${t}. Use what you know from my texts and my People notes (personal only). Draft messages when useful, but send nothing without my OK.`},
  news:{p:t=>`News: ${t}. Use my news topics and today's briefing; search the web when needed, and cite sources.`},
};
// a line Yolkee noticed, under a page's title (with one tap to ask about it)
function pageNote(line,act){if(!line)return "";AA_REG.pgNote=act;return `<p class="aa-note pg-note">${line}${act?`<button type="button" data-pgn>${esc(act.label)}</button>`:""}</p>`;}
document.addEventListener("click",e=>{if(e.target.closest?.("[data-pgn]"))AA_REG.pgNote?.fn();});
/* stores that answer AI assistants (a Shopify store's catalog and cart): many come connected (preset.py), others are
   added by their website (stores.py) */
let SH_STORES=[], SH_ALL=false;
const SH_FEW=5;                                          // the first few; Show All for the rest
function addStoreSheet(){
  sheet({title:"Add a Store",left:"Cancel",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="stSite" type="url" placeholder="shop.example.com" autocomplete="off" autocapitalize="off"></div>
      <p class="foot" style="margin:8px 16px">${esc(name())} looks for the store's own connection for AI assistants. Paying still waits for your OK, on the store's page.</p>
      <p class="foot" id="stErr" style="color:var(--red);margin:4px 16px" hidden></p>
      <div style="padding:8px 16px 20px"><button class="btn-wide" id="stGo">Add</button></div></div>`,
    onOpen:(sh,close)=>{const go=sh.querySelector("#stGo"),err=sh.querySelector("#stErr"),inp=sh.querySelector("#stSite");inp.focus();
      const run=async()=>{err.hidden=true;go.disabled=true;go.textContent="Looking…";
        try{const r=await post("/api/stores",{site:inp.value.trim()});close();toast(`${r.store.name} added`,true);loadShopping();}
        catch(e){err.textContent=e.message;err.hidden=false;go.disabled=false;go.textContent="Add";}};
      go.onclick=run;inp.onkeydown=e=>{if(e.key==="Enter")run();};}});
}
function storeSheet(s){if(!s)return;
  actionSheet({message:`${s.name} · ${s.site}`,actions:[
    {label:`Shop at ${s.name}`,fn:()=>{S.compOpen=true;compSync();input.value=`At ${s.name}, find `;setTimeout(()=>{input.focus();input.setSelectionRange(input.value.length,input.value.length);},30);}},   // you say what
    {label:"Remove",style:"destructive",fn:async()=>{try{await del("/api/stores/"+encodeURIComponent(s.id));loadShopping();}catch(e){toast(e.message);}}},
    {label:"Cancel",style:"cancel"}]});
}
async function loadShopping(){
  try{SH_STORES=(await api("/api/stores")).stores||[];}catch{SH_STORES=SH_STORES||[];}
  const el=$("#v-shopping");
  let d,US=[]; try{[d,SHOP,US]=await Promise.all([api("/api/purchases"),api("/api/shopping").catch(()=>SHOP||{}),api("/api/usuals").then(j=>j.usuals||[]).catch(()=>[])]);}catch(e){el.innerHTML=`<div class="large">Shopping</div>${failHTML(e)}`;failBind(el,()=>loadShopping());return;}
  if(tab()!=="shopping")return; SHOPV=d; SHOP=SHOP||{};
  const pk=d.packages||[], live=(SHOP.orders||[]).filter(o=>!["delivered","failed","cancelled"].includes(o.status));
  const srch=(SHOP.searches||[]).filter(x=>Date.now()/1000-(x.updated||x.created||0)<14*86400).slice(0,5);
  const srRow=x=>{const busy=x.status==="searching"||x.comparing!=null,ready=x.status==="ready"&&(x.results||[]).length;
    return `<div class="row ${ready||x.status==="empty"?"tap":""}" data-srch="${esc(x.id)}" data-st="${esc(x.status)}"><span class="g-ic" style="background:${ready?"#5e5ce6":busy?"#0a84ff":"#8e8e93"}">${busy?`<i class="hr-spin" style="border-color:#fff3;border-top-color:#fff"></i>`:I(AA_SPARK)}</span>
      <span class="txt"><b>${esc(x.q)}</b><small>${busy?"Looking…":ready?`${Math.min(3,x.results.length)} pick${Math.min(3,x.results.length)>1?"s":""} ready`:"No match · Try again"}</small></span>
      ${busy?"":`<button class="ny-done" data-srm="${esc(x.id)}" aria-label="Remove">✕</button>`}</div>`;};
  const pkCard=x=>shipCard({title:x.what||(x.from?`Your ${x.from} order`:"A package"),store:x.from,dom:storeDom({store:x.from}),status:x.status,head:x.label,
      sub:x.status==="ready_for_pickup"?x.where||"":[x.carrier,x.where].filter(Boolean).join(" · "),   // the code is already in the line above
      attr:x.status==="ready_for_pickup"?`data-pkpick="${esc(x.id)}"`:`data-pkm="${esc(x.mail||"")}"`});
  const odCard=o=>{const [h,sub]=shopWhen(o);return shipCard({title:o.title,store:o.store,dom:storeDom(o),status:o.status==="buying"?"ordered":o.status,head:h,sub,attr:`data-ord="${esc(o.id)}"`});};
  const pkRow=x=>`<button class="row tap pk-arr" data-pkm="${esc(x.mail||"")}"><span class="g-ic" style="background:${x.status==="ready_for_pickup"?"#ff9f0a":x.status==="delivered"?"#34c759":"#0a84ff"}">${I(PK_I)}</span>
    <span class="txt"><b>${esc(x.what||x.from||"Package")}</b><small>${esc([x.from,x.where].filter(Boolean).join(" · "))}</small></span><span class="val pk-when ${/today/i.test(x.label)?"now":""}">${esc(x.label)}</span></button>`;
  const odRow=o=>{const [h,sub]=shopWhen(o);return `<button class="row tap" data-ord="${esc(o.id)}"><span class="g-ic" style="background:${o.status==="buying"?"#ff9f0a":"#0a84ff"}">${I(PK_I)}</span>
    <span class="txt"><b>${esc(o.title)}</b><small>${esc([o.store,sub].filter(Boolean).join(" · "))}</small></span><span class="val pk-when">${esc(h)}</span></button>`;};
  const usCard=u=>`<div class="us-card"><span class="us-ic">${siteBadge(u.site,44)}</span>
      <span class="us-t"><b>${esc(u.title)}</b><small>${esc(u.what)}</small></span>
      <span class="us-r">${u.total?`<em>${esc(u.total)}</em>`:""}<button class="us-go" data-usgo="${esc(u.id)}">Order Again</button></span>
      <button class="us-x" data-usx="${esc(u.id)}" aria-label="Remove">${I('<path d="M6 6l12 12M18 6 6 18"/>')}</button></div>`;
  el.innerHTML=`<div class="large">Shopping${titleQuiz("shQuiz",!!d.prefs?.quiz_at,"How do you like to shop?")}</div>
    ${prefsCard("shopping",d.prefs,d.learned,d.suggest)}
    ${US.length?`<div class="section">${secH("Order Again")}<div class="us-list">${US.slice(0,6).map(usCard).join("")}</div></div>`:""}
    ${srch.length?`<div class="section">${secH("Picks")}<div class="list">${srch.map(srRow).join("")}</div></div>`:""}
    <div class="section" id="shStores">${secH("Stores")}<div class="list">${(SH_ALL?SH_STORES:SH_STORES.slice(0,SH_FEW)).map(s=>`<button class="row tap" data-store="${esc(s.id)}">${siteBadge(s.site,30,s.name)}
        <span class="txt"><b>${esc(s.name)}</b><small>${esc([s.site,s.can.includes("cart")?"Search and cart":"Search"].join(" · "))}</small></span><span class="row-more" data-storemore="${esc(s.id)}" role="button" aria-label="More">···</span></button>`).join("")}
      ${!SH_ALL&&SH_STORES.length>SH_FEW?`<button class="row tap" id="shAllStores"><span class="txt"><b style="color:var(--tint)">Show All</b></span><span class="val">${SH_STORES.length}</span>${CHEV}</button>`:""}
      <button class="row tap add-row" id="shAddStore"><span class="txt"><b style="color:var(--tint)">Add a Store…</b></span>${CHEV}</button></div></div>
    ${pk.length||live.length?`<div class="section">${secH("Orders")}<div class="sh-cards">${live.map(o=>shSwipe(odCard(o),"o",o.id)).join("")}${pk.map(x=>shSwipe(pkCard(x),"p",x.id,x.status)).join("")}</div>
      <p class="sh-hint">${IS_PHONE?"Swipe right when it's here, left if it isn't":"Right-click an order when it's here, or if it isn't"}</p></div>`:""}
    <div style="height:28px"></div>`;
  $("#shQuiz").onclick=()=>shopQuiz(d);
  $("#shAddStore").onclick=()=>addStoreSheet();
  const all=$("#shAllStores");if(all)all.onclick=()=>{SH_ALL=true;loadShopping();};
  el.querySelectorAll("[data-store]").forEach(b=>b.onclick=e=>{const st=SH_STORES.find(s=>s.id===b.dataset.store);
    if(e.target.closest("[data-storemore]"))storeSheet(st);else appChat(st,"store");});
  bindPrefs(el,"shopping",d.prefs,d.suggest,()=>loadShopping());
  el.querySelectorAll("[data-srch]").forEach(r=>r.onclick=e=>{if(e.target.closest("[data-srm]"))return;const x=srch.find(y=>y.id===r.dataset.srch);if(!x)return;
    if(r.dataset.st==="ready")picksSheet(x.id);else if(r.dataset.st==="empty")shopGuide(x.q);});
  el.querySelectorAll("[data-srm]").forEach(b=>b.onclick=async e=>{e.stopPropagation();try{await del("/api/shopping/search/"+b.dataset.srm);}catch{}loadShopping();});
  el.querySelectorAll("[data-usgo]").forEach(b=>b.onclick=async()=>{const u=US.find(x=>x.id===b.dataset.usgo);if(!u)return;b.disabled=true;   // on your Mac's Chrome; paying asks you
    try{const j=await post(`/api/usuals/${u.id}/order`,{});SND.play?.("sent");setChat?.(j.chat);nav("#/chat/"+j.chat);}catch(e){toast(e.message);b.disabled=false;}});
  el.querySelectorAll("[data-usx]").forEach(b=>b.onclick=()=>actionSheet({message:"Remove from Order Again?",actions:[{label:"Remove",style:"destructive",
    fn:async()=>{try{await del("/api/usuals/"+b.dataset.usx);}catch{}loadShopping();}},{label:"Cancel",style:"cancel"}]}));
  el.querySelectorAll("[data-ord]").forEach(b=>b.onclick=()=>orderSheet(b.dataset.ord));
  el.querySelectorAll("[data-pkm]").forEach(b=>b.onclick=()=>{if(/^\d+$/.test(b.dataset.pkm))mailSheet(b.dataset.pkm);});
  el.querySelectorAll("[data-pkpick]").forEach(b=>b.onclick=()=>{const x=pk.find(y=>y.id===b.dataset.pkpick)||{};   // waiting for you: tap when you've got it
    actionSheet({title:x.what||"Your package",message:[x.where,x.code?"Code "+x.code:""].filter(Boolean).join(" · "),actions:[
      {label:"I Picked It Up 🎉",fn:async()=>{try{await post(`/api/packages/${x.id}/picked`,{});confetti();try{SND.play("sent");navigator.vibrate?.([12,40,12]);}catch{}toast("Got it! Enjoy 🎉",true);loadShopping();}catch(e){toast(e.message);}}},
      ...(/^\d+$/.test(x.mail||"")?[{label:"See the Email",fn:()=>mailSheet(x.mail)}]:[]),{label:"Cancel",style:"cancel"}]});});
  el.querySelectorAll(".sh-sw").forEach(w=>shipSwipe(w,{
    got:async()=>{try{await post(w.dataset.k==="o"?`/api/shopping/order/${w.dataset.id}/got`:`/api/packages/${w.dataset.id}/got`,{});try{SND.play("sent");navigator.vibrate?.(12);}catch{}toast("Got it",true);loadShopping();}catch(e){toast(e.message);}},
    notYet:()=>{const it=w.dataset.k==="o"?live.find(o=>o.id===w.dataset.id):pk.find(x=>x.id===w.dataset.id);if(it)notYetSheet(it,w.dataset.k);}}));
  clearTimeout(loadShopping.t);   // while Yolkee is still looking, keep the list fresh
  if(srch.some(x=>x.status==="searching"||x.comparing!=null))loadShopping.t=setTimeout(()=>{if(tab()==="shopping"&&!$("#layer .sheet"))loadShopping();},4000);
}
// Live: the store pages on screen the whole time (you watch Yolkee browse), and a guided path on top:
// Search → Choose (a few options, no pictures needed) → Compare (side by side, explained) → Buy
const SL_STEPS=["Search","Choose","Compare","Buy"];
function shopLive(q){
  const phone=IS_PHONE||innerWidth<700; let alive=true, shotUrl="", sid="", S2=null, sel=[], step=0, poll=0;
  sheet({title:"",left:"Done",body:`<div class="sl">
      <div class="sl-top"><div class="sl-head"><b>${esc(q)}</b><div class="sl-steps" id="slSteps"></div></div>
        <div class="sl-say" id="slSay"></div><div class="sl-body" id="slBody"></div><div class="sl-act" id="slAct"></div></div>
      <div class="ws-screen sl-screen ${phone?"phone":""}" id="slScreen"><img id="slShot" alt=""><div class="ws-msg" id="slMsg">${yolkee(46,"typing")}<span>Opening Google Shopping…</span></div></div></div>`,
    onOpen:(el,close0)=>{el.classList.add("ws-sheet","sl-sheet");
      const close=()=>{alive=false;clearTimeout(poll);if(shotUrl)URL.revokeObjectURL(shotUrl);close0();loadShopping();};
      el.querySelector(".navbtn.l").onclick=close;
      const $$=id=>el.querySelector(id), img=$$("#slShot"), scr=$$("#slScreen");
      const say=(t,busy)=>{$$("#slSay").innerHTML=t?`${busy?`<i class="hr-spin"></i>`:yolkee(22,"happy")}<span>${t}</span>`:"";};
      const steps=()=>{$$("#slSteps").innerHTML=SL_STEPS.map((x,i)=>`<span class="${i<step?"done":i===step?"now":""}">${x}</span>`).join("");};
      const res=()=>(S2&&S2.results)||[], L=i=>"ABCDEF"[i];
      const choose=()=>{step=1;steps();const R=res();
        if(!R.length){say(`Reading the page… you can already look below.`,true);$$("#slBody").innerHTML="";$$("#slAct").innerHTML="";return;}
        say(`Pick one, or 2–3 to compare`);
        $$("#slBody").innerHTML=`<div class="sl-list">${R.map((r,i)=>{const o=r.offers[0];return `<button class="sl-opt ${sel.includes(i)?"on":""}" data-i="${i}"><i>${sel.includes(i)?"✓":L(i)}</i>
          <span class="sl-ot"><b>${esc(r.title)}</b><small>${[o?esc(o.store):"",r.rating?`★ ${r.rating}`:"",r.sponsored?"Ad":""].filter(Boolean).join(" · ")}</small></span><span class="sl-pr">${o?shopUsd(o.price):""}</span></button>`;}).join("")}</div>`;
        $$("#slBody").querySelectorAll("[data-i]").forEach(b=>b.onclick=()=>{const i=+b.dataset.i;sel=sel.includes(i)?sel.filter(x=>x!==i):[...sel,i].slice(-3);choose();});
        const o=sel.length===1?R[sel[0]].offers[0]:null;
        $$("#slAct").innerHTML=!sel.length?"":sel.length===1?`<button class="by-go sl-buy" id="slBuy">Buy${o?` at ${esc(o.store)} · ${shopUsd(o.price)}`:""}</button><button class="sl-cmp" id="slCmp">Check other stores</button>`
          :`<button class="by-go sl-buy" id="slCmp">Compare these ${sel.length}</button>`;
        const b=$$("#slBuy");if(b)b.onclick=()=>buyNow(sel[0]);
        const c=$$("#slCmp");if(c)c.onclick=compare;};
      const buyNow=i=>{step=3;steps();close();setTimeout(()=>buySheet(sid,i,0),340);};
      const compare=async()=>{try{await post("/api/shopping/compare",{search:sid,results:sel});}catch(e){return toast(e.message);}step=2;steps();watch();};
      const watch=async()=>{clearTimeout(poll);if(!alive)return;
        const d=await api("/api/shopping").catch(()=>null);const s2=d&&d.searches.find(x=>x.id===sid);if(d)SHOP=d;if(s2)S2=s2;
        const C=s2&&s2.comparison, running=s2&&s2.comparing!=null;
        if(running&&!C){say(esc(s2.doing||"Opening the first product…"),true);
          $$("#slBody").innerHTML=`<div class="sl-list">${sel.map(i=>`<div class="sl-opt on"><i>${L(i)}</i><span class="sl-ot"><b>${esc(res()[i].title)}</b><small>Looking at it now…</small></span></div>`).join("")}</div>`;
          $$("#slAct").innerHTML="";poll=setTimeout(watch,2500);return;}
        if(C&&C.rows.length)return verdict(C);
        if(sel.length===1){const r=res()[sel[0]];say(r.offers.length>1?`Cheapest is ${esc(r.offers[0].store)} at ${shopUsd(r.offers[0].price)}.`:"No better price found.");
          $$("#slBody").innerHTML=`<div class="sl-list">${r.offers.map((o,oi)=>`<button class="sl-opt ${oi===0?"on":""}" data-oi="${oi}"><span class="pd-logo">${siteBadge(storeDom(o),26,o.store)}</span><span class="sl-ot"><b>${esc(o.store)}</b><small>${esc(o.shipping||"")}</small></span><span class="sl-pr">${shopUsd(o.price)}</span></button>`).join("")}</div>`;
          $$("#slBody").querySelectorAll("[data-oi]").forEach(b=>b.onclick=()=>{close();setTimeout(()=>buySheet(sid,sel[0],+b.dataset.oi),340);});$$("#slAct").innerHTML="";return;}
        poll=setTimeout(watch,2500);};
      const verdict=C=>{const R=res(), best=C.best;
        say(esc(C.verdict||"Here's how they compare."));
        $$("#slBody").innerHTML=`<div class="sl-cmpt"><table><thead><tr><th></th>${C.picks.map(i=>`<th class="${i===best?"best":""}"><i>${L(i)}</i>${i===best?`<em>Best pick</em>`:""}</th>`).join("")}</tr></thead>
          <tbody><tr><td>Price</td>${C.picks.map(i=>`<td class="${i===best?"best":""}"><b>${R[i].offers[0]?shopUsd(R[i].offers[0].price):"—"}</b><small>${R[i].offers[0]?esc(R[i].offers[0].store):""}</small></td>`).join("")}</tr>
          ${C.rows.map(r=>`<tr><td>${esc(r.label)}</td>${r.values.map((v,j)=>`<td class="${C.picks[j]===best?"best":""}">${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
        $$("#slAct").innerHTML=`<div class="sl-final">${C.picks.map(i=>{const o=R[i].offers[0];return `<button class="${i===best?"by-go":"sl-cmp"} sl-fb" data-buy="${i}">Buy ${L(i)}${o?` · ${shopUsd(o.price)}`:""}</button>`;}).join("")}</div>`;
        $$("#slAct").querySelectorAll("[data-buy]").forEach(b=>b.onclick=()=>buyNow(+b.dataset.buy));step=2;steps();};
      steps();say("Searching Google Shopping…",true);
      img.onclick=async e=>{const rc=img.getBoundingClientRect();await post("/api/browser/tap",{x:(e.clientX-rc.left)/rc.width,y:(e.clientY-rc.top)/rc.height}).catch(()=>{});};
      scr.addEventListener("wheel",e=>{e.preventDefault();post("/api/browser/scroll",{dy:Math.round(e.deltaY*2)}).catch(()=>{});},{passive:false});
      let y0=null;scr.addEventListener("touchstart",e=>{y0=e.touches[0].clientY;},{passive:true});
      scr.addEventListener("touchend",e=>{if(y0==null)return;const dy=y0-e.changedTouches[0].clientY;y0=null;if(Math.abs(dy)>30)post("/api/browser/scroll",{dy:Math.round(dy*3)}).catch(()=>{});},{passive:true});
      (async()=>{let seq=0;
        while(alive&&el.isConnected){
          try{const rr=await fetch(`/api/browser/frame?after=${seq}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
            if(rr.status===200){seq=+(rr.headers.get("X-Seq")||seq+1);const u=URL.createObjectURL(await rr.blob());
              img.onload=()=>{if(shotUrl&&shotUrl!==u)URL.revokeObjectURL(shotUrl);shotUrl=u;};img.src=u;$$("#slMsg").hidden=true;}
            else if(rr.status!==204)await new Promise(r=>setTimeout(r,800));}catch{await new Promise(r=>setTimeout(r,800));}
          if(document.hidden)await new Promise(r=>setTimeout(r,1500));}
        post("/api/browser/view",{phone:false}).catch(()=>{});})();
      (async()=>{try{const j=await post("/api/shopping/live",{q,phone});sid=j.search.id;S2=j.search;choose();
          for(let n=0;n<40&&alive&&!res().length;n++){await new Promise(r=>setTimeout(r,3000));const d=await api("/api/shopping").catch(()=>null);
            const s2=d&&d.searches.find(x=>x.id===sid);if(s2){S2=s2;SHOP=d;}if(res().length){choose();break;}if(s2&&s2.status==="empty"){say("I couldn't read this page. Pick right on it below.");break;}}}
        catch(e){say(esc(e.message));}})();
    }});
}
/* ---------- Guided shopping: a vague wish → a few quick questions → Yolkee searches (you watch) → 3 that fit,
   each at its cheapest store → buy. Questions are instant (no waiting on the AI), tuned per kind of product. ---------- */
const QUIZ=[
  [/iphone/i,[["Model",["Latest","Pro","Pro Max","Not sure"]],["Storage",["128 GB","256 GB","512 GB","1 TB"]],["Color",["Any color","Black","White","Something bright"]],["Carrier",["Unlocked","AT&T","Verizon","T-Mobile"]]],"iphone"],
  [/shirt|tee\b|t-shirt|dress|jacket|jeans|pants|sweater|hoodie|coat|skirt|shorts|clothes|clothing|outfit|\u8863\u670d|\u88e4|\u88d9|\u5916\u5957/i,[["Size",["XS","S","M","L","XL","XXL"]],["Fit",["Slim","Regular","Relaxed"]],["Color",["Black","White","Neutral","Color"],1],["Budget",["Under $50","$50–100","$100–200","No limit"]]],"clothes"],
  [/head ?phone|earbud|airpod|earphone|buds|headset|\u8033\u673a/i,[["Style",["Earbuds","Over-ear","Not sure"]],["Mostly for",["Commute & travel","Workouts","Calls & work","Home"],1],["Must have",["Noise cancelling","Long battery","Water resistant","Great mic"],1],["Your phone",["iPhone","Android","Both"]],["Budget",["Under $100","$100–200","$200–350","No limit"]]],"audio"],
  [/laptop|macbook|notebook|chromebook|\u7535\u8111/i,[["Mostly for",["School & browsing","Office work","Photo & video","Gaming"],1],["System",["Mac","Windows","Chromebook","Not sure"]],["Size",["13–14 inch","15–16 inch","Not sure"]],["Matters most",["Light","Battery life","Speed","Price"],1],["Budget",["Under $600","$600–1,000","$1,000–1,800","No limit"]]],"laptop"],
  [/\btv\b|television|\u7535\u89c6/i,[["Size",["43–50 in","55–65 in","75 in +"]],["Mostly for",["Movies & shows","Sports","Gaming"],1],["Room",["Bright","Dark","Both"]],["Budget",["Under $400","$400–900","$900–1,800","No limit"]]],"tv"],
  [/phone|iphone|galaxy|pixel|\u624b\u673a/i,[["System",["iPhone","Android","Not sure"]],["Matters most",["Camera","Battery","Size","Price"],1],["Size",["Compact","Standard","Large"]],["Budget",["Under $400","$400–800","$800–1,200","No limit"]]],"phone"],
  [/vacuum|robot vac|\u5438\u5c18/i,[["Kind",["Robot","Cordless stick","Upright","Not sure"]],["Floors",["Mostly hard","Mostly carpet","Mixed"]],["Pets",["Yes","No"]],["Budget",["Under $200","$200–450","$450–800","No limit"]]],"home"],
  [/coffee|espresso|\u5496\u5561/i,[["Kind",["Drip","Espresso","Pods","Not sure"]],["Cups a day",["1–2","3–5","6 +"]],["Matters most",["Easy to use","Taste","Small size","Price"],1],["Budget",["Under $100","$100–300","$300–700","No limit"]]],"kitchen"],
  [/shoe|sneaker|running|\u978b/i,[["For",["Running","Walking","Gym","Everyday"]],["Fit",["Narrow","Regular","Wide"]],["Cushion",["Soft","Balanced","Firm"]],["Budget",["Under $80","$80–150","$150 +"]]],"shoes"],
  [/monitor|display|\u663e\u793a\u5668/i,[["Mostly for",["Work","Gaming","Photo & video"],1],["Size",["24 in","27 in","32 in +"]],["Connects to",["Mac","Windows PC","Both"]],["Budget",["Under $200","$200–450","$450 +"]]],"computer"],
  [/mattress|pillow|\u5e8a\u57ab/i,[["You sleep on your",["Back","Side","Stomach","It varies"]],["Feel",["Soft","Medium","Firm"]],["Size",["Twin","Full","Queen","King"]],["Budget",["Under $500","$500–1,200","$1,200 +"]]],"bed"],
];
const QUIZ_ANY=[["Matters most",["Lowest price","Best quality","Best reviewed","Fast delivery"],1],["Brand",["Any brand","Well-known brands"]],["Budget",["Under $50","$50–150","$150–500","No limit"]]];
const GD_STEPS=["Needs","Search","Pick","Buy"];
// The 3 picks, side by side, each at its cheapest store (from the Shopping page or the "ready" notification)
function picksSheet(sid){
  const S2=(SHOP.searches||[]).find(x=>x.id===sid); if(!S2||!S2.results.length)return;
  const R=S2.results.slice(0,3), C=S2.comparison||{}, best=C.best??0; let pick=best;
  sheet({title:"",left:"Done",onOpen:(el,close)=>{el.classList.add("gd-sheet");
      const draw=()=>{const o=R[pick]&&R[pick].offers[0];
        el.querySelector("#pkBody").innerHTML=`<div class="gd-three">${R.map((r,i)=>{const lo=r.offers[0], hi=r.offers[r.offers.length-1];
          return `<button class="gd-card ${i===pick?"on":""}" data-p="${i}">${i===best?`<em>Best for you</em>`:""}<b>${esc(r.title)}</b>${r.why?`<small>${esc(r.why)}</small>`:""}
            <span class="gd-pr">${lo?shopUsd(lo.total||lo.price):"—"}<span>${lo?esc(lo.store):""}${lo&&lo.member?` · member`:""}</span></span>
            ${lo&&(lo.total||lo.delivery)?`<span class="gd-meta">${[lo.total?"to your door":"",lo.delivery?"arrives "+esc(lo.delivery):""].filter(Boolean).join(" · ")}</span>`:""}${lo&&lo.pick_note?`<span class="gd-mine">${esc(lo.pick_note)}</span>`:lo&&hi&&hi.price>lo.price?`<span class="gd-save">Save ${shopUsd(hi.price-lo.price)} vs ${esc(hi.store)}</span>`:""}</button>`;}).join("")}</div>
          ${C.rows&&C.rows.length?`<div class="sl-cmpt" style="margin-top:12px"><table><tbody>${C.rows.map(r=>`<tr><td>${esc(r.label)}</td>${r.values.slice(0,3).map((v,j)=>`<td class="${j===best?"best":""}">${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`:""}`;
        el.querySelectorAll("[data-p]").forEach(b=>b.onclick=()=>{pick=+b.dataset.p;draw();});
        const g=el.querySelector("#pkBuy");g.textContent=o?`Buy at ${o.store} · ${shopUsd(o.total||o.price)}`:"Buy";g.onclick=()=>{close();setTimeout(()=>buySheet(sid,pick,0),340);};};
      draw();},
    body:`<div class="sl"><div class="sl-top"><div class="sl-head"><b>${esc(S2.q)}</b><div class="sl-steps">${GD_STEPS.map((x,i)=>`<span class="${i<2?"done":i===2?"now":""}">${x}</span>`).join("")}</div></div>
      <div class="sl-say">${yolkee(22,"happy")}<span>${esc(C.verdict||"3 picks, each at its cheapest store")}</span></div>
      <div id="pkBody"></div><div class="sl-act"><button class="by-go sl-buy" id="pkBuy">Buy</button></div></div></div>`});
}
function shopGuide(q){
  const phone=IS_PHONE||innerWidth<700, hit=QUIZ.find(([re])=>re.test(q)), Qs=(hit||[0,QUIZ_ANY])[1], cat=hit?hit[2]:"other";
  const known=(SHOP.where||{})[cat]||"";   // where you bought this kind of thing last time
  let where=null;
  let alive=true, shotUrl="", sid="", S2=null, step=0, poll=0, qi=0, pick=-1; const ans={};
  sheet({title:"",left:"Done",body:`<div class="sl">
      <div class="sl-top"><div class="sl-head"><b>${esc(q)}</b><div class="sl-steps" id="gdSteps"></div></div>
        <div class="sl-say" id="gdSay"></div><div class="sl-body" id="gdBody"></div><div class="sl-act" id="gdAct"></div></div></div>`,
    onOpen:(el,close0)=>{el.classList.add("gd-sheet");
      const close=()=>{alive=false;clearTimeout(poll);if(shotUrl)URL.revokeObjectURL(shotUrl);close0();loadShopping();};
      el.querySelector(".navbtn.l").onclick=close;
      const $$=id=>el.querySelector(id);
      const say=(t,busy)=>{$$("#gdSay").innerHTML=t?`${busy?`<i class="hr-spin"></i>`:yolkee(22,"happy")}<span>${t}</span>`:"";};
      const steps=()=>{$$("#gdSteps").innerHTML=GD_STEPS.map((x,i)=>`<span class="${i<step?"done":i===step?"now":""}">${x}</span>`).join("");};
      // 1) quick questions, one at a time, answers stay visible as chips
      const askWhere=()=>{step=0;steps();say(`Where would you like to shop for ${esc(q)}?`);
        const opts=[...(known?[[`site:${known}`,known.replace(/\.com$/,"")[0].toUpperCase()+known.replace(/\.com$/,"").slice(1),"Last time"]]:[]),["any","Anywhere","Compare all stores"],["mine","My stores","Only where I shop"],["site:","A specific site…","Like uniqlo.com"]];
        $$("#gdBody").innerHTML=`<div class="sl-list">${opts.map(([v,t,sub])=>`<button class="sl-opt" data-w="${esc(v)}"><span class="pd-logo">${v.startsWith("site:")&&v.length>5?siteBadge(v.slice(5),26,t):`<span class="gd-wi">${I(v==="any"?'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>':v==="mine"?'<path d="M4 9l1.5-5h13L20 9M4 9v11h16V9M4 9h16M9 20v-6h6v6"/>':'<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>')}</span>`}</span><span class="sl-ot"><b>${esc(t)}</b><small>${esc(sub)}</small></span>${CHEV}</button>`).join("")}</div>
          <form class="gd-site" id="gdSiteF" hidden><input id="gdSite" placeholder="uniqlo.com" inputmode="url" autocapitalize="off" autocomplete="off" spellcheck="false"><button class="by-go">Go</button></form>`;
        $$("#gdAct").innerHTML="";
        $$("#gdBody").querySelectorAll("[data-w]").forEach(b=>b.onclick=()=>{const v=b.dataset.w;
          if(v==="site:"){const f=$$("#gdSiteF");f.hidden=false;$$("#gdSite").focus();return;}
          where=v.startsWith("site:")?{mode:"site",site:v.slice(5)}:{mode:v};ask();});
        $$("#gdSiteF").onsubmit=e=>{e.preventDefault();const v=$$("#gdSite").value.trim().replace(/^https?:\/\//,"").split("/")[0];
          if(!/\.[a-z]{2,}$/i.test(v))return toast("Type the site, like uniqlo.com");where={mode:"site",site:v.toLowerCase()};ask();};};
      const ask=()=>{step=0;steps();const [label,opts,multi]=Qs[qi];
        say((qi===0?(where&&where.mode==="site"?`On ${esc(where.site)}. `:`Let's find the right ${esc(q)}. `):"")+`${esc(label)}?${multi?` <span class="gd-any">Pick any</span>`:""}`);
        const done=Object.entries(ans).map(([k,v])=>`<span>${esc(v)}</span>`).join("");
        $$("#gdBody").innerHTML=`${done?`<div class="gd-done">${done}</div>`:""}<div class="gd-opts">${opts.map(o=>`<button data-o="${esc(o)}">${esc(o)}</button>`).join("")}</div>
          <div class="gd-prog">${Qs.map((_,i)=>`<i class="${i<qi?"on":i===qi?"now":""}"></i>`).join("")}</div>`;
        const chosen=new Set();
        $$("#gdBody").querySelectorAll("[data-o]").forEach(b=>b.onclick=()=>{const o=b.dataset.o;
          if(multi){chosen.has(o)?chosen.delete(o):chosen.add(o);b.classList.toggle("on");drawAct();return;}
          ans[label]=o;next();});
        const drawAct=()=>{$$("#gdAct").innerHTML=`${multi?`<button class="by-go sl-buy" id="gdNext" ${chosen.size?"":"disabled"}>Next</button>`:""}<button class="sl-cmp" id="gdSkip">${qi===Qs.length-1?"Find them now":"Skip"}</button>`;
          const n=$$("#gdNext");if(n)n.onclick=()=>{ans[label]=[...chosen].join(", ");next();};$$("#gdSkip").onclick=()=>{qi=Qs.length-1;next();};};
        drawAct();};
      const next=()=>{qi++;if(qi<Qs.length)ask();else start();};
      // 2) Off it goes: Yolkee searches on the Mac; you can leave, a notification says when the picks are ready
      const start=async()=>{step=1;steps();$$("#gdAct").innerHTML="";
        $$("#gdBody").innerHTML=`<div class="gd-done">${Object.values(ans).map(v=>`<span>${esc(v)}</span>`).join("")}</div>`;
        say("Got it. I'm on it…",true);
        try{await post("/api/shopping/start",{q,needs:ans,phone,where:where||{mode:"any"},cat});}catch(e){return say(esc(e.message));}
        say(where&&where.mode==="site"?`I'll find the 3 best on ${esc(where.site)}. You can close this, I'll let you know when they're ready.`:`I'll find 3 that fit and the cheapest place for each. You can close this, I'll let you know when they're ready.`);
        $$("#gdAct").innerHTML=`<button class="by-go sl-buy" id="gdOk">OK</button>`;$$("#gdOk").onclick=close;
        setTimeout(()=>{if(alive)close();},2600);};
      askWhere();
    }});
}
function productSheet(sid,ri){
  const s=SHOP.searches.find(x=>x.id===sid), r=s?.results[ri]; if(!r)return;
  const lo=r.offers[0]?.price, hi=r.offers[r.offers.length-1]?.price, span=(hi-lo)||1;
  const dots=r.offers.length>1?`<div class="pd-range"><div class="pd-line">${r.offers.map((o,i)=>`<i style="left:${((o.price-lo)/span*100).toFixed(1)}%" class="${i===0?"best":""}" title="${esc(o.store)} ${shopUsd(o.price)}"></i>`).join("")}</div>
      <div class="pd-ends"><span>${shopUsd(lo)}</span><span>${shopUsd(hi)}</span></div></div>`:"";
  sheet({title:"",left:"Done",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelectorAll("[data-oi]").forEach(b=>b.onclick=()=>{close();setTimeout(()=>buySheet(sid,ri,+b.dataset.oi),320);});},
    body:`<div class="pg pd">${r.image?`<div class="pd-im">${shopImg(r.image,"sp-pic")}</div>`:""}
      ${r.brand?`<small class="pd-brand">${esc(r.brand)}</small>`:""}<h1 class="pd-t">${esc(r.title)}</h1>
      <div class="pd-meta">${r.rating?`<span><b>★</b> ${r.rating}${r.reviews?` · ${esc(r.reviews)} reviews`:""}</span>`:""}${r.sponsored?`<span class="pd-ad">Sponsored</span>`:""}</div>
      ${r.why?`<p class="pd-why">${esc(r.why)}</p>`:""}
      <div class="pd-h"><b>Compare prices</b>${r.offers.length>1?`<small>Save ${shopUsd(hi-lo)} at ${esc(r.offers[0].store)}</small>`:""}</div>${dots}
      <div class="pd-list">${r.offers.map((o,i)=>`<button class="pd-row ${i===0?"best":""}" data-oi="${i}"><span class="pd-logo">${siteBadge(storeDom(o),30,o.store)}</span>
        <span class="pd-s"><b>${esc(o.store)}${o.mine?` <i class="pd-mine">${o.member?"Member":"Your store"}</i>`:""}</b><small>${esc(o.pick_note||o.shipping||o.note||(i===0&&r.offers.length>1?"Lowest price":""))}</small></span><span class="pd-p">${shopUsd(o.price)}</span><span class="pd-buy">Buy</span></button>`).join("")}</div></div>`});
}
function orderSheet(oid){
  const o=SHOP.orders.find(x=>x.id===oid); if(!o)return; const idx=SHOP_STEPS.findIndex(x=>x[0]===o.status), [h,sub]=shopWhen(o);
  const at=k=>{const e=(o.events||[]).find(x=>x.status===k);return e?new Date(e.at*1000).toLocaleDateString("en-US",{month:"short",day:"numeric"}):"";};
  sheet({title:"",left:"Done",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelector("#odTrack").onclick=async()=>{try{await post("/api/shopping/track",{order:o.id});toast(`${name()} is checking`,true);close();}catch(e){toast(e.message);}};
      const c=el.querySelector("#odChat");if(c)c.onclick=()=>{close();nav("#/chat/"+o.chat);};
      el.querySelector("#odDel").onclick=()=>askRemove("order",o.id,o.title,()=>{close();loadShopping();});},
    body:`<div class="pg"><div class="od-top"><span class="sp-oim lg">${shopImg(o.image,"sp-pic")}</span><div><small>${esc(o.store)}${o.order_no?` · Order #${esc(o.order_no)}`:""}</small><h1>${esc(h)}</h1><span>${esc(sub)}</span></div></div>
      <div class="od-tl">${SHOP_STEPS.map(([k,l],i)=>`<div class="od-st ${i<=idx?"on":""} ${i===idx?"now":""}"><i></i><span><b>${l}</b><small>${at(k)||(k==="delivered"&&o.eta&&idx<3?"Expected "+new Date(o.eta+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"}):"")}</small></span></div>`).join("")}</div>
      <div class="hp-rows" style="margin:18px 0 0"><div class="hp-row" style="cursor:default;grid-template-columns:1fr auto"><span class="hp-n">${esc(o.title)}</span><b>${shopUsd(o.total??o.price)}</b></div>
        ${o.tracking?`<div class="hp-row" style="cursor:default;grid-template-columns:1fr auto"><span class="hp-n">${esc(o.carrier||"Tracking")}</span><span style="font-family:var(--mono);font-size:13px">${esc(o.tracking)}</span></div>`:""}</div>
      <button class="hs-go" id="odTrack" style="margin-top:20px">Check Status</button>${o.chat?`<div class="hs-more"><button id="odChat">See the conversation</button></div>`:""}<button class="rm-go" id="odDel">Remove from List</button></div>`});
}
function buySheet(sid,ri,oi){   // like Apple Pay: what, where, when, how much, then one button; or open the store yourself
  const s=SHOP.searches.find(x=>x.id===sid), r=s?.results[ri], o=r?.offers[oi], p=SHOP.profile||{}; if(!o)return;
  const ship=/free/i.test(o.shipping||"")?0:_shipNum(o.shipping), tax=o.total&&o.total>o.price+(ship||0)?o.total-o.price-(ship||0):null;
  sheet({title:"",left:"Cancel",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelector("#byEdit").onclick=()=>{close();setTimeout(shipSheet,320);};
      const hand=el.querySelector("#byOpen");if(hand)hand.onclick=()=>window.open(o.url,"_blank","noopener");
      el.querySelector("#byGo").onclick=async e=>{if(!p.line){close();return setTimeout(shipSheet,320);}
        const bt=e.currentTarget;if(bt.disabled)return;bt.disabled=true;
        try{await post("/api/shopping/buy",{search:sid,result:ri,offer:oi});close();toast(`${name()} is placing your order`,true);loadShopping();}catch(er){toast(er.message);bt.disabled=false;}};},
    body:`<div class="pg ap">
      <div class="ap-head"><span class="pd-logo">${siteBadge(storeDom(o),40,o.store)}</span><div><b>${esc(o.store)}</b><small>${esc(r.title)}</small></div></div>
      <div class="ap-rows">
        <button id="byEdit"><span>Ship to</span><b>${p.line?esc((p.name?p.name+", ":"")+p.line):"Add address"}</b>${CHEV}</button>
        ${o.delivery?`<div><span>Arrives</span><b>${esc(o.delivery)}</b></div>`:""}
        <div><span>Item</span><b>${shopUsd(o.price)}</b></div>
        <div><span>Shipping</span><b>${ship===0?"Free":ship?shopUsd(ship):esc(o.shipping||"At checkout")}</b></div>
        ${tax!=null?`<div><span>Est. tax</span><b>${shopUsd(tax)}</b></div>`:""}
        <div class="ap-total"><span>Total</span><b>${shopUsd(o.total||o.price+(ship||0))}${o.total?"":"<small> + tax</small>"}</b></div></div>
      ${o.pick_note?`<p class="ap-why">${esc(o.pick_note)}</p>`:""}
      <button class="by-go ap-go" id="byGo">${p.line?`Buy with ${esc(name())}`:"Add Delivery Address"}</button>
      ${o.url?`<button class="ap-alt" id="byOpen">Open in ${esc(o.store)} instead</button>`:""}
      <p class="by-note">${I('<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>')}You approve the total first</p></div>`});
}
function _shipNum(t){const m=String(t||"").match(/\$\s?(\d+(?:\.\d{2})?)/);return m?+m[1]:null;}
// Your stores: where you shop (ticked from the logins you saved), memberships, and "only my stores"
async function storesSheet(){
  let st; try{st=await api("/api/shopping/stores");}catch(e){return toast(e.message);}
  const row=x=>`<div class="st-row"><button class="st-pick ${x.chosen?"on":""}" data-d="${x.domain}"><i></i><span class="pd-logo">${siteBadge(x.domain,28,x.name)}</span><span class="st-t"><b>${esc(x.name)}</b>${x.signed_in?`<small>Signed in</small>`:""}</span></button>
    ${x.membership?`<button class="st-mem ${x.member?"on":""}" data-m="${x.domain}" ${x.chosen?"":"hidden"}>${x.member?"✓ ":""}${esc(x.membership)}</button>`:""}</div>`;
  sheet({title:"Your Stores",left:"Cancel",right:"Done",body:`<div class="dl-list st-list">${st.stores.map(row).join("")}</div>
      <div class="dl-list" style="margin-top:14px"><label class="st-only"><span><b>Only my stores</b><small>Skip other sites when comparing</small></span><input type="checkbox" id="stOnly" ${st.only?"checked":""}></label></div>
      `,
    onOpen:el=>{el.querySelectorAll("[data-d]").forEach(b=>b.onclick=()=>{b.classList.toggle("on");const m=el.querySelector(`[data-m="${b.dataset.d}"]`);if(m)m.hidden=!b.classList.contains("on");});
      el.querySelectorAll("[data-m]").forEach(b=>b.onclick=()=>{b.classList.toggle("on");b.textContent=(b.classList.contains("on")?"✓ ":"")+b.textContent.replace(/^✓ /,"");});},
    onRight:async el=>{const chosen=[...el.querySelectorAll("[data-d].on")].map(b=>b.dataset.d), member=[...el.querySelectorAll("[data-m].on")].map(b=>b.dataset.m).filter(d=>chosen.includes(d));
      try{await post("/api/shopping/stores",{chosen,member,only:el.querySelector("#stOnly").checked});toast("Saved",true);}catch(e){toast(e.message);return false;}}});
}
function shipSheet(){   // pick one of the addresses you saved in Settings; type one only when it's somewhere else
  const p=SHOP.profile||{}, saved=p.saved||[], o=p.other||{};
  let pick=p.choice||(saved[0]?.label)||"other";
  const f=(id,ph,v,extra="")=>`<input class="me-in" id="${id}" placeholder="${ph}" value="${esc(v||"")}" ${/autocomplete=/.test(extra)?"":'autocomplete="off"'} ${extra}>`;
  sheet({title:"Deliver To",left:"Cancel",right:"Done",body:`<div class="dl-list">${saved.map(a=>`<button class="dl-row" data-ch="${esc(a.label)}"><i></i><span><b>${esc(a.label)}</b><small>${esc(a.line)}</small></span></button>`).join("")}
        <button class="dl-row" data-ch="other"><i></i><span><b>${saved.length?"Somewhere else":"Address"}</b><small>${o.street?esc([o.street,o.city].filter(Boolean).join(", ")):"Type a new address"}</small></span></button></div>
      <div class="me-box dl-other" hidden><div class="sp-grid">${f("spS","Street",o.street,'autocomplete="address-line1"')}${f("spL","Apt, suite (optional)",o.line2,'autocomplete="address-line2"')}
        <div class="sp-row">${f("spC","City",o.city,'autocomplete="address-level2"')}${f("spT","State",o.state,'autocomplete="address-level1" style="max-width:90px"')}${f("spZ","ZIP",o.zip,'inputmode="numeric" autocomplete="postal-code" style="max-width:110px"')}</div></div></div>
      <div class="me-box"><div class="me-sec">Recipient</div>${f("spN","Name",p.name,'autocomplete="name"')}
        <div class="sp-row" style="margin-top:8px">${f("spP","Phone",p.phone,'inputmode="tel" autocomplete="tel"')}${f("spE","Email",p.email,'inputmode="email" autocomplete="email"')}</div>
        <div class="me-sec">Delivery notes</div>${f("spO","e.g. Leave at front desk",p.notes)}</div>
      `,
    onOpen:el=>{const draw=()=>{el.querySelectorAll("[data-ch]").forEach(b=>b.classList.toggle("on",b.dataset.ch===pick));el.querySelector(".dl-other").hidden=pick!=="other";};
      el.querySelectorAll("[data-ch]").forEach(b=>b.onclick=()=>{pick=b.dataset.ch;draw();if(pick==="other")setTimeout(()=>el.querySelector("#spS").focus(),60);});draw();},
    onRight:async el=>{const v=id=>el.querySelector("#"+id).value.trim();
      if(pick==="other"&&!(v("spS")&&v("spC")&&v("spZ"))){toast("Add the street, city and ZIP");return false;}
      try{SHOP.profile=await post("/api/shopping/profile",{choice:pick,name:v("spN"),phone:v("spP"),email:v("spE"),notes:v("spO"),
        address:pick==="other"?{street:v("spS"),line2:v("spL"),city:v("spC"),state:v("spT"),zip:v("spZ"),country:"United States"}:null});loadShopping();}catch(e){toast(e.message);return false;}}});
}
/* ---------- Nutrition: log a meal (words and/or a photo); Yolkee estimates it ---------- */
const FORK_I='<path d="M7 3v8a2 2 0 0 0 4 0V3M9 11v10M17 3c-2 2-2 6 0 8v10"/>';
function mealsSection(m){
  m={today:[],totals:{},daily:[],...(m||{})};
  const t=m.totals||{}, mx=Math.max(1,...m.daily.map(x=>x.kcal||0));
  const row=x=>`<button class="arow" data-meal="${x.id}">${x.photo?`<img class="ml-ph" src="/api/health/meals/${x.id}/photo" alt="">`:`<span class="ar-i" style="background:#34c759">${I(FORK_I)}</span>`}
    <span class="ar-t"><b>${esc(x.text||(x.estimated?x.kind:"Reading your photo…"))}</b><small>${esc(x.kind)} · ${new Date(x.at*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})}${x.items?.length?" · "+esc(x.items.slice(0,3).join(", ")):""}</small></span><span class="ar-s"><b>${x.estimated?(x.kcal??"—"):"…"}</b></span>${x.estimated?`<small class="ml-u">kcal</small>`:""}</button>`;
  return `<div class="ahs"><h2>Nutrition</h2></div>
    <div class="acard" style="cursor:default">${aHead(FORK_I,"Today","#34c759",new Date().toLocaleDateString("en-US",{month:"short",day:"numeric"}))}
      <span class="ac-b"><span class="ac-v">${(t.kcal||0).toLocaleString()}<small>kcal</small></span>
      <span class="ml-wk">${m.daily.map(x=>`<i style="height:${x.kcal?Math.max(8,x.kcal/mx*100):4}%" class="${x.day===ymd(new Date())?"td":""}" title="${esc(x.day)}: ${x.kcal||0} kcal"></i>`).join("")}</span></span>
      ${t.kcal?`<span class="ml-mac"><span><b>${t.protein||0}g</b> protein</span><span><b>${t.carbs||0}g</b> carbs</span><span><b>${t.fat||0}g</b> fat</span></span>`:""}</div>
    ${(m.today||[]).length?`<div class="alist">${m.today.map(x=>edRow(`meal|${x.id}|`,row(x))).join("")}</div>`:""}
    ${(()=>{const P=m.patterns||{};if(!P.days)return `<p class="ml-hint">Snap a meal to start.</p>`;
      return `<div class="alist ml-pat"><div class="arow" style="cursor:default"><span class="ar-t"><b>${P.streak?`${P.streak}-day streak`:`${P.days} day${P.days>1?"s":""} logged`}</b>
        <small>${P.ready?Object.entries(P.usual).map(([k,v])=>`${k} ~${v}`).join(" · ")||"Keep logging to see your usual times":`${7-P.days} more day${7-P.days>1?"s":""} to see your patterns`}</small></span>${P.avg_kcal?`<span class="ar-s"><b>${P.avg_kcal.toLocaleString()}</b></span><small class="ml-u">kcal/day</small>`:""}</div>
        ${P.ready?`<button class="arow" id="mealPlan"><span class="ar-t"><b style="color:var(--tint)">Plan My Meals</b></span>${CHEV}</button>`:""}</div>`;})()}`;
}
// Home → Log a meal: straight to the camera; the time is now, the meal type from the clock, the rest from the photo
async function shrinkPhoto(f,max=1280){   // a meal photo only needs to be readable
  const bmp=await createImageBitmap(f);const k=Math.min(1,max/Math.max(bmp.width,bmp.height));
  const c=document.createElement("canvas");c.width=Math.round(bmp.width*k);c.height=Math.round(bmp.height*k);c.getContext("2d").drawImage(bmp,0,0,c.width,c.height);
  return await new Promise(r=>c.toBlob(b=>r(b),"image/jpeg",.8));}
// Save under a photo: the iPhone's own Save Image. After the first one, Yolkee asks (in the chat) if every photo should go to Photos.
const PHOTO_YES="Yes, every time", PHOTO_NO="Only when I tap Save";
async function yolkeeSays(text,kind){   // kept in the chat on the Mac, so it's still there next time
  S.msgs=[...(S.msgs||[]),{id:-Date.now(),prompt:"",source:"yolkee",status:"done",result:text,steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000,local:true}];renderChat();
  if(S.chatId&&kind)try{await post(`/api/chats/${S.chatId}/note`,{kind,text});}catch{}}
const PHOTO_Q={
  [PHOTO_YES]:async()=>{let j={};try{j=await post("/api/meals/photos",{on:true});}catch(e){j={ok:false,why:e.message};}
    store.set("yolkee.mealPhotos","1");
    yolkeeSays(j.ok?"Done! 📸 From now on every meal photo goes into Photos on your Mac, and iCloud Photos puts it on your iPhone too. You won't need to tap Save."
      :`Almost there. ${j.why||"Your Mac needs to allow it."} Then just take your next meal photo and I'll handle the rest.`,j.ok?"photo_yes":"photo_yes_wait");},
  [PHOTO_NO]:async()=>{store.set("yolkee.mealPhotos","0");post("/api/meals/photos",{on:false}).catch(()=>{});
    yolkeeSays("Got it. I'll only save a photo when you tap Save. 👍","photo_no");}};
async function savePic(id){const lp=(S.localPics||{})[id];if(!lp)return;
  try{if(navigator.canShare&&navigator.canShare({files:[lp.file]}))await navigator.share({files:[lp.file]});   // choose "Save Image"
    else{const a=document.createElement("a");a.href=lp.url;a.download=lp.file.name||"meal.jpg";document.body.appendChild(a);a.click();a.remove();}}
  catch(e){if(e&&e.name==="AbortError")return;toast("Couldn't save it.");return;}
  lp.saved=true;renderChat();
  if(!store.get("yolkee.photoAsked")){store.set("yolkee.photoAsked","1");
    setTimeout(()=>yolkeeSays("Saved to your Photos 📸 Want me to keep every meal photo in your Photos from now on, so you don't have to tap Save?\n\n```cards\n"+JSON.stringify([{type:"choices",options:[PHOTO_YES,PHOTO_NO]}])+"\n```","photo_ask"),400);}}
function quickMeal(){   // Log a Meal: straight to the camera. A photo from earlier: Food → Calories → Add Photo
  return quickMealPick(IS_PHONE);
}
/* Orders: the email saying it arrived doesn't always come, so you say. Swipe right: Got It. Swipe left: Not Yet,
   and Yolkee can write to the store for you (you see the email before it goes). Long-press does the same. */
const shSwipe=(card,k,id,st)=>`<div class="sh-sw" data-k="${k}" data-id="${esc(id)}"><div class="sh-act got">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}<span>${st==="ready_for_pickup"?"Picked Up":"Got It"}</span></div><div class="sh-act no"><span>Not Yet</span>${I('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')}</div><div class="sh-front">${card}</div></div>`;
function shipSwipe(w,{got,notYet}){
  const f=w.querySelector(".sh-front");let x0=0,y0=0,dx=0,horiz=null,fired=false,t=null;
  const reset=()=>{f.style.transition="transform .25s";f.style.transform="";w.classList.remove("to-got","to-no");};
  const menu=()=>actionSheet({actions:[{label:w.querySelector(".sh-act.got span").textContent,fn:got},{label:"Not Yet",fn:notYet},{label:"Cancel",style:"cancel"}]});
  f.addEventListener("touchstart",e=>{x0=e.touches[0].clientX;y0=e.touches[0].clientY;dx=0;horiz=null;fired=false;f.style.transition="none";clearTimeout(t);
    t=setTimeout(()=>{if(horiz)return;fired=true;try{navigator.vibrate?.(10);}catch{}menu();},520);},{passive:true});
  f.addEventListener("touchmove",e=>{const mx=e.touches[0].clientX-x0,my=e.touches[0].clientY-y0;
    if(horiz===null&&(Math.abs(mx)>8||Math.abs(my)>8)){horiz=Math.abs(mx)>Math.abs(my);clearTimeout(t);}
    if(!horiz)return;dx=Math.max(-140,Math.min(140,mx));f.style.transform=`translateX(${dx}px)`;w.classList.toggle("to-got",dx>24);w.classList.toggle("to-no",dx<-24);},{passive:true});
  f.addEventListener("touchend",()=>{clearTimeout(t);if(!horiz){return;}fired=true;const d=dx;reset();if(d>80)got();else if(d<-80)notYet();setTimeout(()=>{horiz=null;},0);},{passive:true});
  f.addEventListener("click",e=>{if(fired){e.preventDefault();e.stopPropagation();fired=false;}},true);
  f.addEventListener("contextmenu",e=>{e.preventDefault();menu();});
  w.dataset.swipe=1;}
function notYetSheet(it,k){
  const store=k==="o"?it.store:it.from, what=k==="o"?it.title:it.what, mail=k==="o"?"":it.mail||"";
  const facts=[what?`what I ordered: ${what}`:"",it.order_no?`order number ${it.order_no}`:"",it.carrier?`carrier ${it.carrier}`:"",it.tracking?`tracking ${it.tracking}`:"",
    it.eta?`it was due ${it.eta}`:it.label?`last status: ${it.label}`:""].filter(Boolean).join("; ");
  actionSheet({title:what||"Your order",message:"Not here yet?",actions:[
    {label:`Ask ${store||"the Store"} for Me`,fn:async()=>{
      const p=`My order from ${store||"this store"} hasn't arrived (${facts}).${/^\d+$/.test(mail)?` Their email about it is mail id ${mail}: read it, and reply in that thread (reply_to ${mail}).`:" Find the store's email with them in my mail (or their support address)."} Draft a short, polite email asking where it is and when it will come, with the order details. Show me the draft; don't send it until I say so.`;
      try{const j=await post("/api/tasks",{prompt:p,main:true,label:`Ask ${store||"the store"} where it is`});setChat?.(j.chat_id);nav("#/chat/"+j.chat_id);}catch(e){toast(e.message);}}},
    {label:"Track It",fn:()=>{if(k==="o")orderSheet(it.id);else if(/^\d+$/.test(mail))mailSheet(mail);else toast("No tracking yet");}},
    {label:"Cancel",style:"cancel"}]});}
