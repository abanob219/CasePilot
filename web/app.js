"use strict";
const $ = id => document.getElementById(id);
const element = (tag, text, cls) => {
  const node = document.createElement(tag); if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls; return node;
};
function reset(node) { node.replaceChildren(); }
function render(result) {
  const status = $("status"); status.textContent = result.status.toUpperCase();
  status.className = "status " + (result.status === "answered" ? "" : "warn");
  const summary = $("summary"); summary.className = "empty";
  summary.textContent = "Intent: " + result.route + " · routing score " + (result.confidence * 100).toFixed(1) + "% · synthetic evidence";
  const claims = $("claims"); reset(claims);
  result.claims.forEach(c => {
    const card = element("article", undefined, "claim "+c.kind);
    card.append(element("span",c.kind,"type"),element("p",c.text));
    c.citations.forEach(id => {
      const button = element("button","["+id+"]","cite");
      button.addEventListener("click", () => {
        document.querySelectorAll(".highlight").forEach(x=>x.classList.remove("highlight"));
        const ref = document.getElementById("ref-"+id); ref.classList.add("highlight"); ref.scrollIntoView({behavior:"smooth",block:"center"});
      }); card.append(button);
    }); claims.append(card);
  });
  const limits = $("limits"); reset(limits);
  result.limitations.forEach(x=>limits.append(element("p",x,"limit")));
  $("budget").textContent = result.trace.length + " / " + result.tool_budget + " steps";
  const trace = $("trace"); reset(trace); trace.className = "";
  result.trace.forEach((entry,i) => {
    const row = element("div",undefined,"trace-item"), detail = element("div");
    detail.append(element("b",entry.tool.replaceAll("_"," ")),element("pre",JSON.stringify(entry.output,null,2)));
    row.append(element("span",String(i+1),"step"),detail); trace.append(row);
  });
  const refs=$("refs"); reset(refs); refs.className="";
  Object.entries(result.references).forEach(([id,record])=>{
    const card=element("article",undefined,"ref"); card.id="ref-"+id;
    card.append(element("strong",id+" · "+record.site.toUpperCase()),element("p",record.title||record.date));
    card.append(element("p",record.text || (record.late+" late / "+record.shipments+" shipments")));
    refs.append(card);
  });
  if(!refs.children.length) refs.append(element("div","No matching source records.","empty"));
}
async function ask(q){
  $("question").value=q; $("submit").disabled=true; $("status").textContent="Working";
  try{
    const res=await fetch("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:q})});
    const data=await res.json(); if(!res.ok) throw new Error(data.error||"Request failed"); render(data);
  }catch(err){ $("status").textContent="Error"; $("status").className="status warn"; $("summary").textContent=err.message; }
  finally{$("submit").disabled=false;}
}
$("ask").addEventListener("submit",e=>{e.preventDefault();const q=$("question").value.trim();if(q)ask(q)});
document.querySelectorAll(".sample").forEach(button=>button.addEventListener("click",()=>ask(button.dataset.q)));
