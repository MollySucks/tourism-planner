async function openSwapModal(card){
  if(!_customizeEnabled)return
  _swapTargetCard=card
  const nameEl=card.querySelector('.stop-name')
  let placeName=''
  for(const node of nameEl.childNodes){
    if(node.nodeType===3&&node.textContent.trim()){placeName=node.textContent.trim();break}
  }
  _swapTargetStop=(_lastItinerary?.itinerary||[]).find(s=>s.place_name===placeName)||{place_name:placeName}

  document.getElementById('swap-replacing').innerHTML=
    `Replacing: <strong style="color:#e2e8f0">${placeName}</strong> &nbsp;<span class="badge info">${_swapTargetStop.slot_name||''}</span>`
  document.getElementById('swap-results').innerHTML=
    '<div class="empty"><span class="spinner" style="display:inline-block;margin-right:8px"></span>Getting AI suggestions...</div>'
  document.getElementById('swap-modal').style.display='flex'

  const scheduledPlaces=(_lastItinerary?.itinerary||[]).filter(s=>s.place_name!==placeName)
  const slotName=_swapTargetStop.slot_name||'morning'
  const destination=_lastItinerary?.meta?.destination||document.getElementById('g-dest').value.trim()

  try{
    const r=await fetch(`${BASE}/api/itinerary/suggest`,{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({
        destination,
        slot_name:slotName,
        current_stop:_swapTargetStop,
        scheduled_places:scheduledPlaces,
        free_slots:['morning','afternoon','evening','night']
      })
    })
    const d=await r.json()
    if(!r.ok)throw d
    if(!d.alternates?.length){
      document.getElementById('swap-results').innerHTML='<div class="empty">No suggestions found. Try again.</div>'
      return
    }
    let html=`<div style="font-size:.74rem;color:#64748b;margin-bottom:10px">Click any suggestion to replace the stop</div>`
    d.alternates.forEach(alt=>{
      const fee=alt.entry_fee===0?'Free':(alt.entry_fee?`₹${alt.entry_fee}`:'')
      const altEncoded=encodeURIComponent(JSON.stringify(alt))
      html+=`<div class="alt-suggestion" onclick="applySwap(JSON.parse(decodeURIComponent('${altEncoded}')))">
        <div class="alt-sug-name">${alt.place_name}${fee?`<span class="stop-fee">${fee}</span>`:''}</div>
        <div class="alt-sug-meta">
          ${alt.category?`<span>🏷️ ${alt.category}</span>`:''}
          ${alt.opening_hours?`<span>⏰ ${alt.opening_hours}</span>`:''}
          ${alt.duration_hrs?`<span>⏱ ${alt.duration_hrs}h</span>`:''}
          ${alt.lat?`<span>📍 ${alt.lat?.toFixed(3)},${alt.lon?.toFixed(3)}</span>`:''}
        </div>
        ${alt.tip?`<div class="alt-sug-tip">💡 ${alt.tip}</div>`:''}
      </div>`
    })
    document.getElementById('swap-results').innerHTML=html
  }catch(e){
    document.getElementById('swap-results').innerHTML=
      `<div class="warn-banner">Failed: ${JSON.stringify(e.detail||e)}</div>`
  }
}

function applySwap(alt){
  if(!_swapTargetCard||!_swapTargetStop)return
  const fee=alt.entry_fee===0?'Free':(alt.entry_fee?`₹${alt.entry_fee}`:'')
  _swapTargetCard.outerHTML=`
    <div class="stop-card customizable" draggable="true" data-place="${encodeURIComponent(alt.place_name||'')}">
      <div class="stop-time-col">
        <div class="stop-time">${_swapTargetStop.start_time||'--:--'}</div>
        <div class="stop-end-time">${_swapTargetStop.end_time||'--:--'}</div>
        <div style="font-size:.65rem;color:#475569;margin-top:3px">${alt.duration_hrs||1}h</div>
      </div>
      <div class="stop-body">
        <div class="stop-name">
          ${alt.place_name}
          <span class="badge swapped-badge">🔄 swapped</span>
        </div>
        <div class="stop-meta">
          ${alt.category?`<span>🏷️ ${alt.category}</span>`:''}
          ${alt.opening_hours?`<span>⏰ ${alt.opening_hours}</span>`:''}
          ${alt.lat?`<span>📍 ${alt.lat?.toFixed(3)},${alt.lon?.toFixed(3)}</span>`:''}
        </div>
        ${alt.tip?`<div class="stop-tip">💡 ${alt.tip}</div>`:''}
        <div class="stop-actions" style="display:flex">
          <button class="btn-sm btn-purple" onclick="openSwapModal(this.closest('.stop-card'))">🔄 Swap</button>
        </div>
      </div>
      ${fee?`<span class="stop-fee">${fee}</span>`:''}
    </div>`
  const idx=(_lastItinerary?.itinerary||[]).findIndex(s=>s.place_name===_swapTargetStop.place_name)
  if(idx!==-1)_lastItinerary.itinerary[idx]={..._swapTargetStop,...alt,is_alternate:true,swapped:true}
  const newCard=document.querySelector(`.stop-card[data-place="${encodeURIComponent(alt.place_name||'')}"]`)
  if(newCard&&_customizeEnabled){
    newCard.addEventListener('dragstart',handleStopDragStart)
    newCard.addEventListener('dragover',handleStopDragOver)
    newCard.addEventListener('dragend',handleStopDragEnd)
    newCard.addEventListener('drop',handleStopDrop)
  }
  _customizeDirty=true
  document.getElementById('saved-id').textContent=`⚠️ Unsaved changes — ${_lastSavedId}`
  closeSwapModal()
}

function closeSwapModal(e){
  if(e&&e.target!==document.getElementById('swap-modal'))return
  document.getElementById('swap-modal').style.display='none'
  _swapTargetCard=null;_swapTargetStop=null
}
