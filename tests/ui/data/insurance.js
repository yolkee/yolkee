module.exports={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/insurance":{year:"2026",you_owe_year:412.5,plans:[
   {id:"p1",type:"medical",insurer:"Blue Cross Blue Shield",site:"bcbs.com",plan:"PPO Gold 1500",member_id:"XYZ123456789",group:"G-004521",rx_bin:"610014",rx_pcn:"MEDDPRIME",deductible:1500,deductible_met:620,oop_max:5000,oop_met:980,copays:{"Primary care":"$25","Specialist":"$50","Urgent care":"$75","ER":"$250"}},
   {id:"p2",type:"dental",insurer:"Delta Dental",site:"deltadental.com",plan:"PPO",member_id:"D99887766",group:"88123"}],
  claims:[{id:"c1",provider:"Main Street Primary Care",date:"2026-09-12",service:"Office visit",billed:240,you_owe:25,status:"paid"},{id:"c2",provider:"Quest Diagnostics",date:"2026-09-14",service:"Lab work",billed:310,you_owe:62.4,status:"processing"},{id:"c3",provider:"Boston Dental",date:"2026-08-02",service:"Cleaning",billed:180,you_owe:0,status:"denied"}],
  insurers:[{site:"bcbs.com",name:"Blue Cross Blue Shield",url:"https://bcbs.com",state:"ok"}]},
 "/api/health/overview":{},"/api/health/records":{portals:[],records:[{id:"r1",kind:"insurance",title:"Insurance card",date:"2026-01-03",reason:""}],syncing:{}}};
