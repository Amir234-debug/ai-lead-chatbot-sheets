"use strict";
const $ = s => document.querySelector(s);
const paths = {
  chat:"M21 11a9 9 0 0 1-13 8l-5 2 1.5-5A9 9 0 1 1 21 11Z M8 11h.1m4 0h.1m4 0h.1",
  users:"M16 21v-2q0-5-7-5t-7 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q6 3 0 6m1 5q4 1 4 6",
  settings:"M10 2h4l1 3 3 1 3 1 1 4-2 2 1 4-3 3-3-1-2 3H9l-1-3-4-1-2-4 2-2-1-4 3-3 3 1Z M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  plus:"M5 12h14M12 5v14",bot:"M12 8V4H9 M5 8h14q2 0 2 2v9q0 2-2 2H5q-2 0-2-2v-9q0-2 2-2Z M8 13v3m8-3v3M1 13v3m22-3v3",
  spark:"m10 4 2.5 7L19 14l-6.5 2L10 23l-2-7-7-2 7-3Z M19 1v6m-3-3h6",
  bolt:"M14 2 3 14h8l-1 8 11-13h-8Z", arrow:"M5 19 19 5M6 5h13v13",
  send:"M22 2 15 22l-4-9-9-4Z M11 13 22 2",
  scan:"M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5 M15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0M7 18q5-8 10 0",
  notes:"M5 3h14v18H5Z M9 8h6m-6 4h6m-6 4h3",
  download:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  name:"M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21q0-7 8-7t8 7",
  phone:"M4 3h5l2 5-3 3 5 5 3-3 5 2v5Q5 23 3 4Z",
  email:"M2 5h20v14H2Z M2 5l10 8L22 5",
  service:"M3 7h18v14H3Z M9 7V3h6v4M3 12h18m-9-1v3",
  budget:"M20 7H4q-3-2 0-4h14v4M3 5v15h18V7m0 5h-6v4h6",
  timeline:"M3 5h18v16H3Z M3 10h18M8 3v4m8-4v4",
  save:"M12 2 3 6v6q0 6 9 10 9-4 9-10V6Z M8 12l3 3 5-6"
};
function el(tag, text="", cls=""){
  const n=document.createElement(tag);
  n.textContent=text;
  n.className=cls;
  return n;
}
function icon(key){
  const n=el("i");
  n.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[key]+'"/></svg>';
  return n;
}
document.querySelectorAll("[data-i]").forEach(n=>n.replaceWith(icon(n.dataset.i)));
let timer, session=null, kb, live, leads=[], busy=false;
function notice(message){
  clearTimeout(timer);
  $("#notice").textContent=message;
  $("#notice").hidden=false;
  timer=setTimeout(()=>$("#notice").hidden=true,4500);
}
async function api(url,method="GET",payload){
  const res=await fetch("/api/"+url,{method,headers:{"Content-Type":"application/json","X-Leadflow":"1"},body:JSON.stringify(payload)});
  if(!res.ok){
    const msg=(await res.json().catch(()=>({}))).detail;
    throw Error(typeof msg==="string"?msg:res.status===422?"Check the form fields.":"Unable to complete request. Check the server.");
  }
  return res.json();
}
window.addEventListener("unhandledrejection",e=>notice(e.reason.message));
function turn(text,mine=false){
  const row=el("div","",mine?"turn mine":"turn");
  const body=el("div");
  if(!mine){
    const bot=el("span","","bot");
    bot.append(icon("bot"));
    row.append(bot);
  }
  body.append(el("div",text,"bubble"),el("time",new Date().toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})));
  row.append(body);
  $("#messages").append(row);
  const log=$("#messages");
  log.scrollTop=log.scrollHeight-log.clientHeight<55?0:log.scrollHeight;
  return row;
}
function rating(score){
  return el("span",score||"Unscored","rating "+(score||""));
}
function profile(data={}){
  $("#score").replaceChildren(rating(data.score));
  document.querySelectorAll(".meter span").forEach((n,i)=>{
    n.style.background=i<["","Cold","Warm","Hot"].indexOf(data.score)?getComputedStyle($("#score span")).color:"";
  });
  $("#fields").replaceChildren();
  for(const [k,label] of Object.entries({name:"Full name",phone:"Phone / WhatsApp",email:"Email",service:"Service",budget:"Budget",timeline:"Timeline"})){
    const row=el("div","","field");
    row.append(icon(k),label,el("span",data[k]||"—",data[k]?"":"missing"));
    $("#fields").append(row);
  }
  $("#summary").textContent=data.summary||"Customer intent will appear here as the conversation unfolds.";
  $("#saving").replaceChildren(icon("save"),data.source==="Pending"?"Saved locally · Sync pending":data.source?"Saved to "+data.source:"Auto-saves when contact details are shared");
}
function reset(){
  session=null;
  $("#message").value="";
  $("#messages").replaceChildren(el("div","Today","day"));
  turn("Hi there! 👋 Welcome to "+kb.name+".\nHow can I help you today?");
  profile();
}
$("#reset").onclick=reset;
$("#prompts").onclick=e=>{
  const button=e.target.closest("button");
  if(!button||busy)return;
  if(live && button.dataset.text.includes("+92") && !confirm("This test will save a sample contact to your live spreadsheet. Continue?"))return;
  $("#message").value=button.dataset.text;
  $("#send").requestSubmit();
};
$("#message").onkeydown=e=>{
  if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){
    e.preventDefault();
    $("#send").requestSubmit();
  }
};
$("#send").onsubmit=async e=>{
  e.preventDefault();
  const input=$("#message"), message=input.value.trim();
  if(!message||busy||!kb)return;
  function pending(value){
    busy=value;
    document.querySelectorAll("#reset,#prompts button,#send button").forEach(n=>n.disabled=value);
  }
  pending(true);
  input.value="";
  const sent=turn(message,true), waiting=turn("•••");
  try{
    const data=await api("chat","POST",{message,session_id:session});
    session=data.session_id;
    waiting.remove();
    turn(data.reply);
    profile(data);
    if(data.fallback)notice("OpenAI unavailable. Using a local reply.");
    if(!$("#leads").hidden)refresh();
  }catch(err){
    waiting.remove();
    sent.remove();
    if(!input.value)input.value=message;
    notice(err.message);
  }finally{pending(false);}
};
function render(){
  const today=new Date().toDateString();
  $("#stats").replaceChildren();
  for(const [label,value] of [["Total leads",leads.length],["Hot leads",leads.filter(r=>r.score==="Hot").length],["Synced today",leads.filter(r=>new Date(r.synced_at).toDateString()===today).length]]){
    const card=el("article",label);
    card.append(el("strong",value));
    $("#stats").append(card);
  }
  $("#retry").hidden=!live||!leads.some(r=>r.source==="Pending");
  const body=$("tbody");
  body.replaceChildren();
  for(const r of leads){
    if($("#rating").value&&r.score!==$("#rating").value||$("#stage").value&&r.status!==$("#stage").value||
      !Object.values(r).join(" ").toLowerCase().includes($("#search").value.toLowerCase().trim()))continue;
    const row=el("tr"), phone=el("td"), status=el("td"), score=el("td");
    if(r.phone){
      const link=el("a",r.phone);
      link.href="https://wa.me/"+r.phone.replace(/\D/g,"");
      link.target="_blank";
      link.rel="noopener noreferrer";
      link.title="Chat on WhatsApp";
      link.append(icon("arrow"));
      phone.append(link);
    }else phone.textContent="—";
    const select=$("#stage").cloneNode(true);
    select.removeAttribute("id");
    select.firstElementChild.remove();
    select.setAttribute("aria-label","Status for "+(r.name||r.email||r.phone));
    select.value=r.status;
    select.onchange=async()=>{
      select.disabled=true;
      try{
        Object.assign(r,await api("leads/"+r.id,"PATCH",{status:select.value}));
        render();
      }finally{select.disabled=false;select.value=r.status;}
    };
    status.append(select);
    score.append(rating(r.score));
    row.title=[r.summary,r.budget,r.timeline].filter(Boolean).join(" · ");
    row.append(el("td",r.name||"—"),phone,el("td",r.email||"—"),el("td",r.service||"—"),score,el("td",new Date(r.timestamp).toLocaleString()),status,el("td",r.source));
    body.append(row);
  }
  $("#empty").hidden=!!body.children.length;
  $("#empty").textContent=leads.length?"No matching leads.":"No leads yet. Try a sample conversation or load sample data.";
}
async function refresh(url="leads"){
  leads=await api(url,url==="leads"?"GET":"POST");
  render();
}
for(const id of ["samples","retry"])$("#"+id).onclick=async e=>{
  const btn=e.currentTarget;
  btn.disabled=true;
  try{await refresh(id);}finally{btn.disabled=false;}
};
$(".filters").oninput=render;
document.querySelectorAll("nav button").forEach(btn=>btn.onclick=()=>{
  document.querySelectorAll("section").forEach(s=>s.hidden=s.id!==btn.dataset.page);
  $("nav .active").classList.remove("active");
  btn.classList.add("active");
  if(btn.dataset.page==="leads")refresh();
});
function add(group,item={}){
  const box=el("fieldset");
  const labels=group==="services"?{name:"Service name",keywords:"Keywords (comma separated)",pricing:"Pricing and delivery"}:{question:"Question",answer:"Answer"};
  for(const [key,title] of Object.entries(labels)){
    const label=el("label",title), input=el(["answer","pricing"].includes(key)?"textarea":"input");
    input.required=true;
    input.maxLength=1500;
    input.name=key;
    input.value=item[key]||"";
    label.append(input);
    box.append(label);
  }
  const remove=el("button","Remove");
  remove.type="button";
  remove.onclick=()=>box.remove();
  box.append(remove);
  $("#"+group).append(box);
}
$("#addService").onclick=()=>add("services");
$("#addFAQ").onclick=()=>add("faqs");
$("#edit").onsubmit=async e=>{
  e.preventDefault();
  function read(group){
    return Array.from(document.querySelectorAll("#"+group+" fieldset"),box=>Object.fromEntries(Array.from(box.elements).filter(n=>n.name).map(n=>[n.name,n.value])));
  }
  const services=read("services");
  if(!services.length)return notice("Add at least one service.");
  kb=await api("knowledge","PUT",{name:$("#company").value,contact:$("#contact").value,services,faqs:read("faqs")});
  $("#business").textContent=kb.name;
  if(!session&&!busy)reset();
  notice("Business knowledge saved.");
};
async function init(){
  const data=await api("setup");
  kb=data.knowledge;
  live=data.live;
  $("#mode").replaceChildren(el("b"),live?"Live OpenAI + Google Sheets":"Demo Mode (CSV Fallback)");
  $("#current").textContent=live?"Live OpenAI + Google Sheets":"Demo CSV Mode";
  for(const [key,ok] of Object.entries(data.checks))$("#checks").append(el("div",(ok?"✓  ":"○  ")+key+(ok?" configured":" missing")));
  $("#business").textContent=$("#company").value=kb.name;
  $("#contact").value=kb.contact;
  for(const group of ["services","faqs"])kb[group].forEach(item=>add(group,item));
  reset();
}
init();
