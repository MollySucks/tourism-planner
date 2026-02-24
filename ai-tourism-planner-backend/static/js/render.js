function renderItinerary(d,ms,container='gr'){
  const m=d.meta||{}
  let html=meta(true,ms,
    `<span class="badge info">${m.total_places||''} places</span>`+
    `<span class="badge info">🗺️ ${m.destination||''} • ${m.days||''}d</span>`+
    (m.unscheduled_count?`<span class="badge warn">⚠️ ${m.unscheduled_count} unscheduled</span>`:'')
  )
  if(d.weather_warnings?.length)
    d.weather_warnings.forEach(w=>html+=`<div class="warn-banner">${w}</div>`)

  const byDay={}
  ;(d.itinerary||[]).forEach(s=>{(byDay[s.day]=byDay[s.day]||[]).push(s)})
  const slotInfo={}
  ;(d.slot_template||[]).forEach(s=>{slotInfo[s.slot_id]={meal_gap:s.meal_gap_after}})

  Object.entries(byDay).sort((a,b)=>+a[0]-+b[0]).forEach(([day,stops])=>{
    html+=`<div class="day-section"><div class="day-header">🗓️ Day ${day}</div>`
    const bySlot={}
    stops.forEach(s=>{(bySlot[s.slot_name]=bySlot[s.slot_name]||[]).push(s)})
    const slotOrder=['morning','afternoon','evening','night']
    slotOrder.forEach(sn=>{
      const prevIdx=slotOrder.indexOf(sn)-1
      if(prevIdx>=0){
        const gapId=`day${day}_${slotOrder[prevIdx]}`
        const gap=slotInfo[gapId]?.meal_gap
        if(gap)html+=`<div class="meal-gap">🍽️ ${gap}</div>`
      }
      const slotStops=bySlot[sn]
      if(!slotStops?.length)return
      const col=SLOT_COLORS[sn]||'94a3b8'
      html+=`<div class="slot-section"><div class="slot-header" style="border-left:3px solid #${col};padding-left:10px">${SLOT_ICONS[sn]||''} ${sn.toUpperCase()}</div>`
      slotStops.forEach((s,idx)=>{
        if(idx>0&&s.travel_mins_from_prev>0)
          html+=`<div class="travel-row">🚗 ${s.travel_mins_from_prev} min travel</div>`
        const fee=s.entry_fee===0?'Free':(s.entry_fee?`₹${s.entry_fee}`:'')
        html+=`<div class="stop-card${s.is_alternate?' alt-card':''}${s.pinned?' pinned-card':''}${s.added_manually?' added-card':''}" data-place="${encodeURIComponent(s.place_name||'')}">
          <div class="stop-time-col">
            <div class="stop-time">${s.start_time}</div>
            <div class="stop-end-time">${s.end_time}</div>
            <div style="font-size:.65rem;color:#475569;margin-top:3px">${s.duration_hrs}h</div>
          </div>
          <div class="stop-body">
            <div class="stop-name">
              ${s.place_name}
              ${s.pinned?'<span class="badge pinned-badge">📌 pinned</span>':''}
              ${s.is_alternate?'<span class="badge alt">alt</span>':''}
              ${s.swapped?'<span class="badge swapped-badge">🔄 swapped</span>':''}
              ${s.added_manually?'<span class="badge" style="background:#0f4c2a;color:#34d399">➕ added</span>':''}
              ${s.priority>=5?'<span class="badge warn">⭐must</span>':''}
            </div>
            <div class="stop-meta">
              ${s.category?`<span>🏷️ ${s.category}</span>`:''}
              ${s.lat?`<span>📍 ${s.lat?.toFixed(3)},${s.lon?.toFixed(3)}</span>`:''}
              ${s.opening_hours?`<span>⏰ ${s.opening_hours}</span>`:''}
            </div>
            ${s.tip?`<div class="stop-tip">💡 ${s.tip}</div>`:''}
            <div class="stop-actions" style="display:none">
              <button class="btn-sm btn-red" onclick="deleteStop(this)">🗑 Remove</button>
              <button class="btn-sm btn-purple" onclick="openSwapModal(this.closest('.stop-card'))">🔄 Swap</button>
            </div>
          </div>
          ${fee?`<span class="stop-fee">${fee}</span>`:''}
        </div>`
      })
      html+='</div>'
    })
    html+='</div>'
  })

  // ── Unscheduled section (with ➕ Add buttons) ───────────────
  if(d.unscheduled?.length){
    html+=`<div class="unsched-section"><div class="unsched-header">⚠️ ${d.unscheduled.length} unscheduled — click ➕ in Customize mode to add</div>`
    d.unscheduled.forEach(u=>{
      const encodedU=encodeURIComponent(JSON.stringify(u))
      html+=`<div class="unsched-item">
        <div>
          <strong style="font-size:.86rem">${u.place_name}</strong>
          <span style="color:#64748b;font-size:.74rem;margin-left:8px">${u.category||''} • ${u.duration_hrs}h</span>
          ${u.tip?`<div style="font-size:.72rem;color:#94a3b8;margin-top:3px;font-style:italic">💡 ${u.tip}</div>`:''}
        </div>
        <div style="display:flex;align-items:center;gap:7px">
          <span class="badge warn">unscheduled</span>
          <button class="btn-sm btn-green unsched-add-btn" style="display:none"
            onclick="addUnscheduledStop(this,JSON.parse(decodeURIComponent('${encodedU}')))">➕ Add</button>
        </div>
      </div>`
    })
    html+='</div>'
  }

  html+=`<span class="raw-toggle" onclick="rawToggle('gen')">{ } Raw JSON</span><div class="raw-json" id="rj-gen">${JSON.stringify(d,null,2)}</div>`
  showResult(container,html)
}
