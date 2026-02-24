// ── Tab switcher ──────────────────────────────────────────────
function tab(i){
  document.querySelectorAll('.tab').forEach((t,j)=>t.classList.toggle('active',i===j))
  document.querySelectorAll('.panel').forEach((p,j)=>p.classList.toggle('active',i===j))
}

// ── Ping backend ──────────────────────────────────────────────
async function ping(){
  const dot=document.getElementById('dot'),txt=document.getElementById('stxt')
  dot.className='';txt.textContent='Pinging...'
  try{
    const r=await fetch(BASE+'/health');const d=await r.json()
    dot.className='on';txt.textContent=`✅ Online — ${d.llm} | ${d.env} | v${d.version}`
  }catch{
    dot.className='';txt.textContent='❌ Offline — run: uvicorn main:app --reload'
  }
}

// ── Button loading state ──────────────────────────────────────
function setLoad(bid,iid,on,lbl=''){
  const b=document.getElementById(bid),ic=document.getElementById(iid)
  if(!b)return
  b.disabled=on
  if(on){ic.className='spinner';ic.textContent=''}
  else{ic.className='';ic.textContent=lbl}
}

// ── Result meta header ────────────────────────────────────────
function meta(ok,ms,extras=''){
  return `<div class="rmeta"><span class="badge ${ok?'ok':'err'}">${ok?'✅ Success':'❌ Error'}</span><span class="badge info">⏱ ${ms}ms</span>${extras}</div>`
}

// ── Raw JSON toggle ───────────────────────────────────────────
function rawToggle(id){
  const el=document.getElementById('rj-'+id)
  if(el)el.style.display=el.style.display==='block'?'none':'block'
}

// ── Show result HTML into a container ────────────────────────
function showResult(elId,html){
  document.getElementById(elId).innerHTML=html
}

window.addEventListener('load',()=>setTimeout(ping,400))
