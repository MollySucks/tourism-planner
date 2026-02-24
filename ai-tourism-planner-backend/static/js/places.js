async function searchPlaces(){
  const dest=document.getElementById('sp-d').value.trim()
  const cat=document.getElementById('sp-c').value
  const lim=document.getElementById('sp-l').value
  if(!dest){alert('Enter destination');return}
  setLoad('spb','spi',true);const t0=Date.now()
  try{
    const r=await fetch(`${BASE}/api/places/search?destination=${encodeURIComponent(dest)}&category=${cat}&limit=${lim}`)
    const d=await r.json();const ms=Date.now()-t0
    if(!r.ok)throw d
    let html=meta(true,ms,`<span class="badge info">${d.count} found</span>`)
    if(!d.count)html+=`<div class="empty">🔍 No results.</div>`
    else{
      html+='<div class="places-grid">'
      d.places.forEach(p=>{html+=`<div class="place-card"><div class="place-name">${p.place_name}</div><div class="place-meta">${p.address?`<div>📍 ${p.address}</div>`:''} ${p.rating?`<div>⭐ ${p.rating}</div>`:''}<div style="color:#475569;font-size:.69rem;margin-top:3px">${p.source}</div></div></div>`})
      html+='</div>'
    }
    html+=`<span class="raw-toggle" onclick="rawToggle('sp')">{ } Raw JSON</span><div class="raw-json" id="rj-sp">${JSON.stringify(d,null,2)}</div>`
    showResult('spr',html)
  }catch(e){
    showResult('spr',meta(false,Date.now()-t0)+`<div class="warn-banner">${JSON.stringify(e.detail||e,null,2)}</div>`)
  }finally{setLoad('spb','spi',false,'🔍 Search')}
}

async function enrichPlace(){
  const name=document.getElementById('ep-n').value.trim()
  const city=document.getElementById('ep-c').value.trim()
  if(!name||!city){alert('Enter place and city');return}
  setLoad('epb','epi',true);const t0=Date.now()
  try{
    const r=await fetch(BASE+'/api/places/enrich',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({place_name:name,city})})
    const d=await r.json();const ms=Date.now()-t0
    if(!r.ok)throw d
    let html=meta(true,ms,`<span class="badge info">${name}</span>`)
    html+='<div class="enrich-grid">'
    const F=[['opening_hours','⏰ Hours'],['closed_on','🚪 Closed'],['entry_fee_indian','🇮🇳 Indian Fee'],['entry_fee_foreign','🌍 Foreign Fee'],['best_time_to_visit','☀️ Best Time'],['avg_visit_duration_hrs','⏱ Duration (hrs)'],['local_tip','💡 Tip'],['nearby_food','🍽️ Nearby Food']]
    F.forEach(([k,l])=>{
      const v=d[k];if(v===undefined||v===null)return
      const val=Array.isArray(v)?v.join(', '):(k.includes('fee')&&typeof v==='number'?`₹${v}`:v)
      html+=`<div class="enrich-item"><div class="enrich-label">${l}</div><div class="enrich-value">${val}</div></div>`
    })
    html+=`</div><span class="raw-toggle" onclick="rawToggle('ep')">{ } Raw JSON</span><div class="raw-json" id="rj-ep">${JSON.stringify(d,null,2)}</div>`
    showResult('epr',html)
  }catch(e){
    showResult('epr',meta(false,Date.now()-t0)+`<div class="warn-banner">${JSON.stringify(e.detail||e,null,2)}</div>`)
  }finally{setLoad('epb','epi',false,'✨ Enrich')}
}
