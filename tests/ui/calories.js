// Food → tap the calories card: any day's meals (fix one, add one you forgot by typing or with a photo), a daily goal,
// and a chart once a few days are logged. Log a Meal itself goes straight to the camera.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const iso=d=>{const x=new Date(d);return `${x.getFullYear()}-${String(x.getMonth()+1).padStart(2,"0")}-${String(x.getDate()).padStart(2,"0")}`;};
const T=iso(Date.now()),Y=iso(Date.now()-864e5),now=Date.now()/1000;const posts=[],asked=[];let G=null;
const hist=[...Array(10)].map((_,i)=>({day:iso(Date.now()-(9-i)*864e5),kcal:i%3===1?null:1500+i*80}));
const DAY={[T]:{day:T,meals:[{id:"a1",text:"Oatmeal",kind:"Breakfast",at:now-9000,kcal:320,protein:12,carbs:55,fat:6,estimated:true},{id:"a2",text:"",kind:"Lunch",at:now-600,kcal:null,estimated:false}],totals:{kcal:320,protein:12,carbs:55,fat:6}},
 [Y]:{day:Y,meals:[],totals:{kcal:0}}};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/food":{prefs:{},meals:{today:[],totals:{kcal:320},goal:2000}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/food",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};w.URL.createObjectURL=()=>"blob:x";
  w.fetch=async(u,o)=>{const full=String(u),p=full.split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,typeof o.body==="string"?o.body:"",o.headers||{}]);
    if(p==="/api/health/calories/goal"){const k=JSON.parse(o.body).kcal;G=k?+k:null;}
    let body=R[p]||{ok:true};if(p==="/api/health/calories"){const dd=new URLSearchParams(full.split("?")[1]).get("day");asked.push(dd);body={...(DAY[dd]||{day:dd,meals:[],totals:{}}),goal:G,history:hist};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.HTMLInputElement.prototype.click=function(){if(this.type!=="file")return;w.__cap=this.getAttribute("capture");Object.defineProperty(this,"files",{value:[new w.File(["x"],"p.jpg",{type:"image/jpeg"})]});setTimeout(()=>this.onchange&&this.onchange(),10);};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;w.shrinkPhoto=async f=>f;const sheetTop=()=>[...d.querySelectorAll(".sheet")].pop();
 let v=d.querySelector("#v-food");ok(/of 2,000 kcal today/.test(v.textContent),"Food card: today against your goal");
 w.quickMealPick=c=>{w.__qm=c;};w.quickMeal();ok(w.__qm===true,"Log a Meal: straight to the camera");
 v.querySelector("#ntCal").click();await W(600);v=d.querySelector("#v-food");
 ok(w.location.hash==="#/food/calories"&&/Calories/.test(v.textContent)&&/Today/.test(v.textContent),"tap the card: Calories, today");
 ok(/Oatmeal/.test(v.textContent)&&/320 kcal/.test(v.textContent)&&/Reading your photo/.test(v.textContent),"every meal of the day, one still being read");
 ok(v.querySelector(".cal-ch rect")&&/kcal a day on average/.test(v.textContent),"a few days logged: a chart and your average");
 // set a goal
 v.querySelector("#calGoal").click();await W(200);sheetTop().querySelector("#cgK").value="2000";sheetTop().querySelector(".navbtn.r").click();await W(500);v=d.querySelector("#v-food");
 ok(/of 2,000 kcal/.test(v.textContent)&&/1,680 left/.test(v.textContent)&&v.querySelector(".cal-ch line"),"daily goal: what's left today, and a goal line on the chart");
 // fix a meal
 v.querySelector('[data-cmeal="a1"]').click();await W(200);let sh=sheetTop();ok(sh&&sh.querySelector("#ceK").value==="320","tap a meal: edit its numbers");
 sh.querySelector("#ceK").value="280";sh.querySelector('[data-ck="Snack"]').click();sh.querySelector(".navbtn.r").click();await W(400);
 const e=posts.find(p=>p[0]==="/api/health/meals/a1/edit");ok(e&&/"kcal":"280"/.test(e[1])&&/"kind":"Snack"/.test(e[1]),"…saved: 280 kcal, now a snack");
 // yesterday: add a meal you forgot, by typing
 d.querySelector("#calPrev").click();await W(400);v=d.querySelector("#v-food");ok(asked.includes(Y)&&/Yesterday/.test(v.textContent)&&/Nothing logged this day/.test(v.textContent),"‹ goes to yesterday");
 v.querySelector("#calType").click();await W(200);sh=sheetTop();sh.querySelector("#ctT").value="ramen";sh.querySelector('[data-ck="Dinner"]').click();sh.querySelector(".navbtn.r").click();await W(400);
 const ty=posts.find(p=>p[0]==="/api/health/meals"&&/ramen/.test(p[1]));ok(ty&&JSON.parse(ty[1]).when===Y+"T19:00"&&JSON.parse(ty[1]).kind==="Dinner","Type It: logged as yesterday's dinner");
 // a photo from the library, for yesterday
 v=d.querySelector("#v-food");v.querySelector("#calPhoto").click();await W(300);ok(!w.__cap,"Add Photo: the photo library (not the camera)");
 sh=sheetTop();ok(sh&&/Which Meal/.test(sh.textContent),"…which meal?");sh.querySelector('[data-ck="Lunch"]').click();sh.querySelector(".navbtn.r").click();await W(500);
 const ph=posts.find(p=>p[0]==="/api/health/meals"&&p[2]["X-When"]);ok(ph&&ph[2]["X-When"]===Y+"T12:30"&&ph[2]["X-Kind"]==="Lunch","…logged as yesterday's lunch, and you stay on Calories");
 ok(w.location.hash==="#/food/calories","still on Calories");
 ok(d.querySelector("#calNext")&&!d.querySelector("#calNext").disabled,"› back toward today");
 d.querySelector("#calNext").click();await W(300);ok(d.querySelector("#calNext").disabled,"…never past today");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
