async function genItinerary(){
  const ints=[...document.querySelectorAll('.cbg input:checked')].map(c=>c.value)
  const body={
    destination:document.getElementById('g-dest').value.trim(),
    days:+document.getElementById('g-days').value,
    budget:document.getElementById('g-budget').value,
    travel_type:document.getElementById('g-type').value,
    mood:document.getElementById('g-mood').value,
    interests:ints,
    travel_dates:document.getElementById('g-date').value||null,
    avoid_crowded:document.getElementById('g-crowd').checked,
    accessibility_needs:document.getElementById('g-access').checked
  }
  if(!body.destination){alert('Enter a destination');return}
  setLoad('gb','gi',true)
  _customizeEnabled=false;_customizeDirty=false;_lastSavedId=null
  document.getElementById('saveb').style.display='none'
  document.getElementById('custb').style.display='none'
  document.getElementById('savecb').style.display='none'
  document.getElementById('saved-id').textContent=''
  const t0=Date.now()
  try{
    const r=await fetch(BASE+'/api/itinerary/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
    const d=await r.json();const ms=Date.now()-t0
    if(!r.ok)throw d
    _lastItinerary=d
    renderItinerary(d,ms)
    document.getElementById('saveb').style.display='inline-flex'
  }catch(e){
    showResult('gr',meta(false,Date.now()-t0)+`<div class="warn-banner">${JSON.stringify(e.detail||e,null,2)}</div>`)
  }finally{setLoad('gb','gi',false,'⚡ Generate')}
}

async function saveItinerary(){
  if(!_lastItinerary){alert('Generate first');return}
  setLoad('saveb','savei',true)
  try{
    const r=await fetch(`${BASE}/api/itinerary/save?user_id=test_user_01`,{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(_lastItinerary)
    })
    const d=await r.json()
    if(!r.ok)throw d
    _lastSavedId=d.itinerary_id
    document.getElementById('saved-id').textContent=`✅ Saved: ${_lastSavedId}`
    document.getElementById('custb').style.display='inline-flex'
    document.getElementById('savecb').style.display='none'
    _customizeEnabled=false;_customizeDirty=false
  }catch(e){alert('Save failed: '+JSON.stringify(e.detail||e))}
  finally{setLoad('saveb','savei',false,'💾 Save to Firebase')}
}

function enterCustomize(){
  if(!_lastSavedId){alert('Save to Firebase first');return}
  _customizeEnabled=true;_customizeDirty=false
  document.getElementById('savecb').style.display='inline-flex'
  document.getElementById('custb').style.display='none'
  document.getElementById('saved-id').textContent=`🛠️ Customizing: ${_lastSavedId}`
  if(!document.getElementById('customize-banner')){
    const banner=document.createElement('div')
    banner.id='customize-banner';banner.className='customize-banner'
    banner.innerHTML=`<span>🛠️ <strong>Customize Mode ON</strong> — Drag to reorder · 🔄 Swap to replace with AI suggestion</span>
      <button class="btn-sm btn-gray" onclick="exitCustomize()">✖ Cancel</button>`
    const gr=document.getElementById('gr')
    gr.insertBefore(banner,gr.firstChild)
  }
  initDragAndDrop()
  document.querySelectorAll('.stop-actions').forEach(el=>el.style.display='flex')
}

function exitCustomize(){
  _customizeEnabled=false;_customizeDirty=false
  document.getElementById('savecb').style.display='none'
  document.getElementById('custb').style.display='inline-flex'
  document.getElementById('saved-id').textContent=`✅ Saved: ${_lastSavedId}`
  const banner=document.getElementById('customize-banner')
  if(banner)banner.remove()
  document.querySelectorAll('.stop-card').forEach(c=>{
    c.removeAttribute('draggable')
    c.classList.remove('customizable','dragging','drop-target')
  })
  document.querySelectorAll('.stop-actions').forEach(el=>el.style.display='none')
}

async function saveCustomChanges(){
  if(!_lastSavedId){alert('Save to Firebase first');return}
  if(!_customizeDirty){
    document.getElementById('saved-id').textContent=`✅ No changes — already saved: ${_lastSavedId}`
    return
  }
  setLoad('savecb','saveci',true)
  const preferredOrder=[...document.querySelectorAll('.stop-card')].map(card=>{
    const nameEl=card.querySelector('.stop-name')
    if(!nameEl)return null
    for(const node of nameEl.childNodes)
      if(node.nodeType===3&&node.textContent.trim())return node.textContent.trim()
    return nameEl.textContent.trim().split('\n')[0].trim()
  }).filter(Boolean)

  const updated=JSON.parse(JSON.stringify(_lastItinerary))
  const reordered=[]
  preferredOrder.forEach(name=>{
    const match=(updated.itinerary||[]).find(s=>s.place_name===name)
    if(match)reordered.push(match)
  })
  ;(updated.itinerary||[]).forEach(s=>{
    if(!reordered.find(o=>o.place_name===s.place_name))reordered.push(s)
  })
  updated.itinerary=reordered
  updated.user_customization={preferred_place_order:preferredOrder,updated_at:new Date().toISOString()}
  try{
    const r=await fetch(`${BASE}/api/itinerary/update/${encodeURIComponent(_lastSavedId)}`,{
      method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify(updated)
    })
    const d=await r.json()
    if(!r.ok)throw d
    _lastItinerary=updated;_customizeDirty=false
    document.getElementById('saved-id').textContent=`✅ Changes saved: ${_lastSavedId}`
    exitCustomize()
  }catch(e){alert('Save failed: '+JSON.stringify(e.detail||e))}
  finally{setLoad('savecb','saveci',false,'✅ Save Changes')}
}

// ── GENERATE ──────────────────────────────────────────────────
async function genItinerary(){
  const ints=[...document.querySelectorAll('.cbg input:checked')].map(c=>c.value)
  const body={
    destination:document.getElementById('g-dest').value.trim(),
    days:+document.getElementById('g-days').value,
    budget:document.getElementById('g-budget').value,
    travel_type:document.getElementById('g-type').value,
    mood:document.getElementById('g-mood').value,
    interests:ints,
    travel_dates:document.getElementById('g-date').value||null,
    avoid_crowded:document.getElementById('g-crowd').checked,
    accessibility_needs:document.getElementById('g-access').checked
  }
  if(!body.destination){alert('Enter a destination');return}
  setLoad('gb','gi',true)
  _customizeEnabled=false;_customizeDirty=false;_lastSavedId=null
  document.getElementById('saveb').style.display='none'
  document.getElementById('custb').style.display='none'
  document.getElementById('savecb').style.display='none'
  document.getElementById('loadb').style.display='none'
  document.getElementById('saved-id').textContent=''
  const t0=Date.now()
  try{
    const r=await fetch(BASE+'/api/itinerary/generate',{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
    })
    const d=await r.json();const ms=Date.now()-t0
    if(!r.ok)throw d
    _lastItinerary=d
    renderItinerary(d,ms)
    document.getElementById('saveb').style.display='inline-flex'
    document.getElementById('loadb').style.display='inline-flex'
  }catch(e){
    showResult('gr',meta(false,Date.now()-t0)+`<div class="warn-banner">${JSON.stringify(e.detail||e,null,2)}</div>`)
  }finally{setLoad('gb','gi',false,'⚡ Generate')}
}

// ── SAVE TO FIREBASE ──────────────────────────────────────────
async function saveItinerary(){
  if(!_lastItinerary){alert('Generate first');return}
  setLoad('saveb','savei',true)
  try{
    const r=await fetch(`${BASE}/api/itinerary/save?user_id=test_user_01`,{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(_lastItinerary)
    })
    const d=await r.json()
    if(!r.ok)throw d
    _lastSavedId=d.itinerary_id
    document.getElementById('saved-id').textContent=`✅ Saved: ${_lastSavedId}`
    document.getElementById('custb').style.display='inline-flex'
    document.getElementById('savecb').style.display='none'
    _customizeEnabled=false;_customizeDirty=false
  }catch(e){alert('Save failed: '+JSON.stringify(e.detail||e))}
  finally{setLoad('saveb','savei',false,'💾 Save to Firebase')}
}

// ── LOAD SAVED ITINERARY (Feature 5) ─────────────────────────
async function loadItinerary(){
  const id=document.getElementById('load-id-input').value.trim()
  if(!id){alert('Enter an itinerary ID');return}
  setLoad('loadb','loadi',true)
  const t0=Date.now()
  try{
    const r=await fetch(`${BASE}/api/itinerary/${encodeURIComponent(id)}`)
    const d=await r.json();const ms=Date.now()-t0
    if(!r.ok)throw d
    // d.itinerary is the saved object (has meta, itinerary, slot_template etc)
    const saved=d.itinerary
    _lastItinerary=saved
    _lastSavedId=id
    renderItinerary(saved,ms)
    document.getElementById('saved-id').textContent=`📂 Loaded: ${id}`
    document.getElementById('saveb').style.display='inline-flex'
    document.getElementById('custb').style.display='inline-flex'
    document.getElementById('savecb').style.display='none'
    document.getElementById('loadb').style.display='inline-flex'
    _customizeEnabled=false;_customizeDirty=false
  }catch(e){
    alert('Load failed: '+JSON.stringify(e.detail||e))
  }finally{setLoad('loadb','loadi',false,'📂 Load')}
}

// ── ENTER CUSTOMIZE MODE ──────────────────────────────────────
function enterCustomize(){
  if(!_lastSavedId){alert('Save to Firebase first');return}
  _customizeEnabled=true;_customizeDirty=false
  document.getElementById('savecb').style.display='inline-flex'
  document.getElementById('custb').style.display='none'
  document.getElementById('saved-id').textContent=`🛠️ Customizing: ${_lastSavedId}`
  if(!document.getElementById('customize-banner')){
    const banner=document.createElement('div')
    banner.id='customize-banner';banner.className='customize-banner'
    banner.innerHTML=`
      <span>🛠️ <strong>Customize Mode ON</strong> — 
        Drag to reorder &nbsp;·&nbsp; 
        🔄 Swap with AI suggestion &nbsp;·&nbsp; 
        🗑 Delete stop &nbsp;·&nbsp; 
        ➕ Add from unscheduled
      </span>
      <button class="btn-sm btn-gray" onclick="exitCustomize()">✖ Cancel</button>`
    const gr=document.getElementById('gr')
    gr.insertBefore(banner,gr.firstChild)
  }
  initDragAndDrop()
  document.querySelectorAll('.stop-actions').forEach(el=>el.style.display='flex')
  // Show "Add" buttons on unscheduled items
  document.querySelectorAll('.unsched-add-btn').forEach(el=>el.style.display='inline-flex')
}

// ── EXIT CUSTOMIZE MODE ───────────────────────────────────────
function exitCustomize(){
  _customizeEnabled=false;_customizeDirty=false
  document.getElementById('savecb').style.display='none'
  document.getElementById('custb').style.display='inline-flex'
  document.getElementById('saved-id').textContent=`✅ Saved: ${_lastSavedId}`
  const banner=document.getElementById('customize-banner')
  if(banner)banner.remove()
  document.querySelectorAll('.stop-card').forEach(c=>{
    c.removeAttribute('draggable')
    c.classList.remove('customizable','dragging','drop-target')
  })
  document.querySelectorAll('.stop-actions').forEach(el=>el.style.display='none')
  document.querySelectorAll('.unsched-add-btn').forEach(el=>el.style.display='none')
}

// ── SAVE CUSTOM CHANGES (PATCH) ───────────────────────────────
async function saveCustomChanges(){
  if(!_lastSavedId){alert('Save to Firebase first');return}
  if(!_customizeDirty){
    document.getElementById('saved-id').textContent=`✅ No changes — already saved: ${_lastSavedId}`
    return
  }
  setLoad('savecb','saveci',true)
  const preferredOrder=[...document.querySelectorAll('.stop-card')].map(card=>{
    const nameEl=card.querySelector('.stop-name')
    if(!nameEl)return null
    for(const node of nameEl.childNodes)
      if(node.nodeType===3&&node.textContent.trim())return node.textContent.trim()
    return nameEl.textContent.trim().split('\n')[0].trim()
  }).filter(Boolean)

  const updated=JSON.parse(JSON.stringify(_lastItinerary))

  // Keep only stops that are still in DOM (deleted ones removed)
  const reordered=[]
  preferredOrder.forEach(name=>{
    const match=(updated.itinerary||[]).find(s=>s.place_name===name)
    if(match)reordered.push(match)
  })
  updated.itinerary=reordered
  updated.user_customization={
    preferred_place_order:preferredOrder,
    deleted_places:_deletedPlaces,
    added_places:_addedPlaces,
    updated_at:new Date().toISOString()
  }
  try{
    const r=await fetch(`${BASE}/api/itinerary/update/${encodeURIComponent(_lastSavedId)}`,{
      method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify(updated)
    })
    const d=await r.json()
    if(!r.ok)throw d
    _lastItinerary=updated;_customizeDirty=false
    _deletedPlaces=[];_addedPlaces=[]
    document.getElementById('saved-id').textContent=`✅ Changes saved: ${_lastSavedId}`
    exitCustomize()
  }catch(e){alert('Save failed: '+JSON.stringify(e.detail||e))}
  finally{setLoad('savecb','saveci',false,'✅ Save Changes')}
}

// ── DELETE A STOP (Feature 1) ─────────────────────────────────
function deleteStop(btn){
  if(!_customizeEnabled)return
  const card=btn.closest('.stop-card')
  if(!card)return
  const nameEl=card.querySelector('.stop-name')
  let placeName=''
  for(const node of nameEl.childNodes)
    if(node.nodeType===3&&node.textContent.trim()){placeName=node.textContent.trim();break}

  // Confirm before delete
  if(!confirm(`Remove "${placeName}" from itinerary?`))return

  // Track deleted places
  _deletedPlaces.push(placeName)

  // Remove from DOM
  card.style.transition='opacity .3s,transform .3s'
  card.style.opacity='0'
  card.style.transform='translateX(30px)'
  setTimeout(()=>card.remove(),300)

  // Remove from _lastItinerary memory
  if(_lastItinerary?.itinerary){
    _lastItinerary.itinerary=_lastItinerary.itinerary.filter(s=>s.place_name!==placeName)
  }

  _customizeDirty=true
  document.getElementById('saved-id').textContent=`⚠️ Unsaved changes — ${_lastSavedId}`
}

// ── ADD FROM UNSCHEDULED (Feature 2) ─────────────────────────
function addUnscheduledStop(btn, placeData){
  if(!_customizeEnabled)return

  // Show a small day/slot picker inline
  const item=btn.closest('.unsched-item')
  if(!item)return

  // If picker already open, close it
  const existingPicker=item.querySelector('.slot-picker')
  if(existingPicker){existingPicker.remove();return}

  const days=_lastItinerary?.meta?.days||1
  let dayOptions=''
  for(let i=1;i<=days;i++)dayOptions+=`<option value="${i}">Day ${i}</option>`

  const picker=document.createElement('div')
  picker.className='slot-picker'
  picker.innerHTML=`
    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;align-items:center">
      <select id="pick-day-${placeData.place_name}" style="background:#0f1117;border:1px solid #334155;color:#e2e8f0;padding:4px 8px;border-radius:6px;font-size:.76rem">
        ${dayOptions}
      </select>
      <select id="pick-slot-${placeData.place_name}" style="background:#0f1117;border:1px solid #334155;color:#e2e8f0;padding:4px 8px;border-radius:6px;font-size:.76rem">
        <option value="morning">🌅 Morning</option>
        <option value="afternoon">☀️ Afternoon</option>
        <option value="evening">🌇 Evening</option>
        <option value="night">🌙 Night</option>
      </select>
      <button class="btn-sm btn-green" onclick="confirmAddStop(this,'${encodeURIComponent(JSON.stringify(placeData))}')">✅ Add</button>
      <button class="btn-sm btn-gray" onclick="this.closest('.slot-picker').remove()">✖</button>
    </div>`
  item.appendChild(picker)
}

function confirmAddStop(btn, encodedData){
  const placeData=JSON.parse(decodeURIComponent(encodedData))
  const name=placeData.place_name
  const day=+document.getElementById(`pick-day-${name}`).value
  const slot=document.getElementById(`pick-slot-${name}`).value

  // Build a stop card object
  const newStop={
    ...placeData,
    day,
    slot_name:slot,
    start_time:'--:--',
    end_time:'--:--',
    travel_mins_from_prev:0,
    is_alternate:false,
    added_manually:true
  }

  // Add to _lastItinerary
  if(_lastItinerary?.itinerary){
    _lastItinerary.itinerary.push(newStop)
  }
  _addedPlaces.push(name)

  // Find the correct slot section in DOM and inject card
  const slotSections=document.querySelectorAll('.slot-section')
  let targetSection=null
  slotSections.forEach(sec=>{
    const header=sec.querySelector('.slot-header')
    if(header&&header.textContent.toLowerCase().includes(slot)){
      // Check if the section is inside the correct day
      const daySection=sec.closest('.day-section')
      const dayHeader=daySection?.querySelector('.day-header')
      if(dayHeader&&dayHeader.textContent.includes(`Day ${day}`)){
        targetSection=sec
      }
    }
  })

  const cardHTML=`
    <div class="stop-card customizable added-card" draggable="true" data-place="${encodeURIComponent(name)}">
      <div class="stop-time-col">
        <div class="stop-time">--:--</div>
        <div class="stop-end-time">--:--</div>
        <div style="font-size:.65rem;color:#475569;margin-top:3px">${placeData.duration_hrs||1}h</div>
      </div>
      <div class="stop-body">
        <div class="stop-name">
          ${name}
          <span class="badge" style="background:#0f4c2a;color:#34d399">➕ added</span>
        </div>
        <div class="stop-meta">
          ${placeData.category?`<span>🏷️ ${placeData.category}</span>`:''}
          ${placeData.opening_hours?`<span>⏰ ${placeData.opening_hours}</span>`:''}
        </div>
        ${placeData.tip?`<div class="stop-tip">💡 ${placeData.tip}</div>`:''}
        <div class="stop-actions" style="display:flex">
          <button class="btn-sm btn-red" onclick="deleteStop(this)">🗑 Remove</button>
          <button class="btn-sm btn-purple" onclick="openSwapModal(this.closest('.stop-card'))">🔄 Swap</button>
        </div>
      </div>
      ${placeData.entry_fee===0?'<span class="stop-fee">Free</span>':(placeData.entry_fee?`<span class="stop-fee">₹${placeData.entry_fee}</span>`:'')}
    </div>`

  if(targetSection){
    targetSection.insertAdjacentHTML('beforeend',cardHTML)
  } else {
    // Fallback: append to end of first day section
    const firstDay=document.querySelector('.day-section')
    if(firstDay)firstDay.insertAdjacentHTML('beforeend',cardHTML)
  }

  // Re-attach drag listeners to new card
  const newCard=document.querySelector(`.stop-card[data-place="${encodeURIComponent(name)}"]`)
  if(newCard&&_customizeEnabled){
    newCard.addEventListener('dragstart',handleStopDragStart)
    newCard.addEventListener('dragover',handleStopDragOver)
    newCard.addEventListener('dragend',handleStopDragEnd)
    newCard.addEventListener('drop',handleStopDrop)
  }

  // Hide the unscheduled item
  const item=btn.closest('.unsched-item')
  if(item){
    item.style.opacity='0.4'
    item.style.pointerEvents='none'
    const pickerEl=item.querySelector('.slot-picker')
    if(pickerEl)pickerEl.remove()
    const addBtn=item.querySelector('.unsched-add-btn')
    if(addBtn){addBtn.textContent='✅ Added';addBtn.disabled=true}
  }

  _customizeDirty=true
  document.getElementById('saved-id').textContent=`⚠️ Unsaved changes — ${_lastSavedId}`
}

