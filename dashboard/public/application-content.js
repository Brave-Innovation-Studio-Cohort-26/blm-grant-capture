(function(){
"use strict";
var dialogId="application-workspace-dialog";
function api(path,options){options=options||{};options.credentials="include";options.headers=Object.assign({Accept:"application/json"},options.headers||{});return fetch("/api"+path,options).then(async function(r){var data=await r.json().catch(function(){return {} });if(!r.ok)throw new Error(data.detail||"Request failed ("+r.status+")");return data;});}
function el(tag,attrs,text){var n=document.createElement(tag);Object.keys(attrs||{}).forEach(function(k){n.setAttribute(k,attrs[k]);});if(text!==undefined)n.textContent=text;return n;}
function section(title,desc){var s=el("section",{"class":"application-content-section"});s.appendChild(el("h3",{"class":"ts-title"},title));if(desc)s.appendChild(el("p",{"class":"ts-small"},desc));return s;}
function field(label,name,tag,value){var l=el("label",{},label);var input=el(tag||"textarea",{name:name});if(value!==undefined)input.value=value;l.appendChild(input);return l;}
function form(action){var f=el("form",{"data-content-action":action});f.addEventListener("submit",submit);return f;}
function jsonField(label,name,value){return field(label,name,"textarea",JSON.stringify(value||{}));}
async function hydrate(){
 var d=document.getElementById(dialogId);if(!d||!d.open||d.querySelector("[data-application-content]"))return;
 var id=Number((d.querySelector(".ts-overline")||{}).textContent?.match(/APPLICATION #(\d+)/)?.[1]);if(!id)return;
 var host=el("div",{"data-application-content":"1"});d.appendChild(host);
 try{
  var r=await Promise.all([api("/applications/organization-profile"),api("/applications/"+id+"/narratives"),api("/applications/"+id+"/review")]);
  var org=r[0],narratives=r[1].items||[],reviews=r[2].items||[];
  var s=section("Reusable organization profile","Shared details are managed by an administrator and can be reused across grant applications.");
  var pf=form("profile");pf.appendChild(field("Legal name","legal_name","input",org.legal_name||""));pf.appendChild(field("Mission","mission","textarea",org.mission||""));pf.appendChild(field("EIN","ein","input",org.ein||""));pf.appendChild(jsonField("Address JSON","address",org.address));pf.appendChild(jsonField("Contact JSON","contact",org.contact));pf.appendChild(field("Programs JSON array","programs","textarea",JSON.stringify(org.programs||[])));pf.appendChild(jsonField("Standard answers JSON","standard_answers",org.standard_answers));pf.appendChild(el("button",{type:"submit",class:"btn btn-outline"},"Save organization profile"));s.appendChild(pf);host.appendChild(s);
  s=section("Application narrative","Save named narrative sections as immutable versions. Print from the browser to create a PDF copy.");
  var nf=form("narrative");["organization_background","statement_of_need","program_description","goals_outcomes","evaluation_plan","sustainability"].forEach(function(k){nf.appendChild(field(k.replace(/_/g," "),k,"textarea",""));});  if(narratives.length&&narratives[0].sections){Object.keys(narratives[0].sections).forEach(function(k){var input=nf.elements.namedItem(k);if(input)input.value=narratives[0].sections[k];});}
  nf.appendChild(el("button",{type:"submit",class:"btn btn-primary"},"Save narrative version"));
  nf.appendChild(el("button",{type:"button",class:"btn btn-outline","data-print-narrative":"1"},"Print narrative"));
  nf.querySelector("[data-print-narrative]").addEventListener("click",function(){var w=window.open("","_blank");if(!w)return;var html="<h1>Application "+id+" narrative</h1>";Array.from(nf.querySelectorAll("label")).forEach(function(l){var t=l.querySelector("textarea");if(t)html+="<h2>"+l.firstChild.textContent+"</h2><p>"+t.value.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/\n/g,"<br>")+"</p>";});w.document.write("<!doctype html><title>Application narrative</title>"+html);w.document.close();w.print();});
  s.appendChild(nf);s.appendChild(el("ul",{"class":"detail-list"},narratives.map(function(x){return "Version "+x.version+" · "+new Date(x.created_at).toLocaleString();}).join("\n")||"No narrative versions yet."));host.appendChild(s);
  s=section("Internal review and approval","Move the application to Internal review using the existing status control. An administrator other than the creator must record the decision.");
  var rf=form("review");var select=el("select",{name:"decision"});select.appendChild(el("option",{value:"changes_requested"},"Changes requested"));select.appendChild(el("option",{value:"approved"},"Approve for submission"));var l=el("label",{},"Decision");l.appendChild(select);rf.appendChild(l);rf.appendChild(field("Reviewer comments","comments","textarea",""));rf.appendChild(el("button",{type:"submit",class:"btn btn-outline"},"Record review decision"));s.appendChild(rf);s.appendChild(el("ul",{"class":"detail-list"},reviews.map(function(x){return x.decision+" · "+(x.comments||"No comments");}).join("\n")||"No review decisions yet."));host.appendChild(s);
 }catch(e){host.appendChild(el("p",{role:"alert",class:"lifecycle-alert"},e.message));}
 async function submit(ev){ev.preventDefault();var f=ev.currentTarget,action=f.dataset.contentAction,values={};new FormData(f).forEach(function(v,k){values[k]=v;});
  try{
   if(action==="profile"){["address","contact","programs","standard_answers"].forEach(function(k){values[k]=JSON.parse(values[k]|| (k==="programs"?"[]":"{}"));});await api("/applications/organization-profile",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});}
   if(action==="narrative"){await api("/applications/"+id+"/narratives",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({sections:values})});}
   if(action==="review"){await api("/applications/"+id+"/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});}
   host.remove();hydrate();
  }catch(e){var out=el("p",{role:"alert",class:"lifecycle-alert"},e.message);f.appendChild(out);}
 }
}
var observer=new MutationObserver(hydrate);
function start(){if(document.body)observer.observe(document.body,{childList:true,subtree:true});hydrate();}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start);else start();
})();
