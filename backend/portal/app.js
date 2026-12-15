"use strict";
const $=id=>document.getElementById(id);
let token="",role="",selected=null,offset=0,nextOffset=null,busy=false;
const problems=["maize_1","maize_2","maize_3","maize_4","tomato_1","tomato_2","tomato_3","tomato_4","beans_1","beans_2","beans_3","beans_4","potato_1","potato_2","potato_3","potato_4","cabbage_1","cabbage_2","cabbage_3","cabbage_4"];
for(const id of problems){const opt=document.createElement("option");opt.value=id;opt.textContent=id;$("problem").append(opt)}
function message(s){$("message").textContent=s}
async function api(path,method="GET",body){
 const r=await fetch(path,{method,headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body),cache:"no-store",redirect:"error"});
 if(!r.ok)throw new Error("Request refused (HTTP "+r.status+"). Reload the queue and check your role.");
 return r.json();
}
async function work(fn){if(busy)return;busy=true;try{await fn()}catch(e){message(e.message)}finally{busy=false}}
function clearSelection(){selected=null;$("selected").replaceChildren();$("events").replaceChildren();$("actions").hidden=true;$("submit").hidden=true;$("audit").hidden=true;$("editor").hidden=role!=="admin";$("title").value="";$("body").value="";$("source").value="";$("note").value=""}
function choose(row){
 clearSelection();selected=row;
 const heading=document.createElement("h3");heading.textContent=row.title;
 const p=document.createElement("p");p.textContent=row.problem_id+" · "+row.status+" · Revision "+row.revision;
 const b=document.createElement("pre");b.textContent=row.body+"\n\nReference: "+row.source_url+(row.review_note?"\n\nReview note: "+row.review_note:"");
 $("selected").append(heading,p,b);
 $("audit").hidden=false;
 $("actions").hidden=!(role==="expert"&&row.status==="submitted");
 $("submit").hidden=!(role==="admin"&&row.status==="draft");
 $("editor").hidden=!(role==="admin"&&["draft","returned"].includes(row.status));
 if(!$("editor").hidden){$("problem").value=row.problem_id;$("title").value=row.title;$("body").value=row.body;$("source").value=row.source_url}
}
async function load(reset=true){
 if(reset)offset=0;
 const status=$("filter").value;
 const result=await api("/v1/staff/reviews?offset="+offset+(status?"&status="+encodeURIComponent(status):""));
 nextOffset=result.next_offset;$("next").hidden=nextOffset===null;
 $("queue").replaceChildren();$("stats").replaceChildren();
 for(const state of ["draft","submitted","reviewed","returned"]){const el=document.createElement("div");el.className="stat";const n=document.createElement("strong");n.textContent=result.items.filter(r=>r.status===state).length;el.append(n,document.createTextNode(state+" on page"));$("stats").append(el)}
 for(const row of result.items){const b=document.createElement("button");b.className="item";b.textContent=row.title;const sub=document.createElement("small");sub.textContent=row.problem_id+" · "+row.status+" · v"+row.revision;b.append(sub);b.onclick=()=>{if(!busy)choose(row)};$("queue").append(b)}
 if(!result.items.length)$("queue").textContent="No records on this page.";
 clearSelection();
}
$("connect").onclick=()=>work(async()=>{token=$("token").value.trim();$("token").value="";try{const s=await api("/v1/staff/me");role=s.role;$("identity").textContent=s.label+" / "+role;await load();$("login").hidden=true;$("workspace").hidden=false;message("Connected. Development only.")}catch(e){token="";role="";throw e}});
$("logout").onclick=()=>{if(busy)return;token="";role="";clearSelection();$("queue").replaceChildren();$("stats").replaceChildren();$("workspace").hidden=true;$("login").hidden=false;$("identity").textContent="Not connected";message("Disconnected.")};
$("refresh").onclick=()=>work(()=>load());$("filter").onchange=()=>work(()=>load());$("next").onclick=()=>work(async()=>{if(nextOffset!==null){offset=nextOffset;await load(false)}});
$("new").onclick=()=>{if(!busy)clearSelection()};
$("save").onclick=()=>work(async()=>{const body={problem_id:$("problem").value,title:$("title").value,body:$("body").value,source_url:$("source").value};if(selected){body.expected_revision=selected.revision;await api("/v1/staff/reviews/"+selected.id,"PUT",body)}else await api("/v1/staff/reviews","POST",body);await load();message("Draft saved.")});
$("submit").onclick=()=>work(async()=>{if(!selected)return;await api("/v1/staff/reviews/"+selected.id+"/submit","POST",{expected_revision:selected.revision});await load();message("Submitted for expert review.")});
async function decide(decision){if(!selected)return;await api("/v1/staff/reviews/"+selected.id+"/decision","POST",{expected_revision:selected.revision,decision,note:$("note").value});await load();message("Decision recorded. Publication remains blocked.")}
$("approve").onclick=()=>work(()=>decide("reviewed"));$("return").onclick=()=>work(()=>decide("returned"));
$("audit").onclick=()=>work(async()=>{if(!selected)return;const a=await api("/v1/staff/reviews/"+selected.id+"/audit");$("events").replaceChildren();for(const row of a.items){const p=document.createElement("pre");p.textContent=row.occurred_at+" · "+row.action+" · revision "+row.revision+"\n"+JSON.stringify(row.detail);$("events").append(p)}if(a.next_offset!==null){const p=document.createElement("p");p.textContent="Showing first 50 audit events; additional events accessible via API.";$("events").append(p)}});
