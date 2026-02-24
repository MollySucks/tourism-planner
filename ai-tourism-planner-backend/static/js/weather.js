async function getWeather(){
  const city=document.getElementById('wc').value.trim()
  const days=document.getElementById('wd').value
  if(!city){alert('Enter city');return}
  setLoad('wb','wi',true);const t0=Date.now()
  try{
    const r=await fetch(`${BASE}/api/weather/forecast?city=${encodeURIComponent(city)}&days=${days}`)
    const d=await r.json();const ms=Date.now()-t0
    if(!r.ok)throw d
    let html=meta(true,ms,`<span class="badge ${d.has_warnings?'warn':'ok'}">${d.has_warnings?'⚠️ Warnings':'✅ Clear'}</span>`)
    if(d.warnings?.length)d.warnings.forEach(w=>html+=`<div class="warn-banner">${w}</div>`)
    if(!d.forecast?.length)html+=`<div class="empty">💬 Add OPENWEATHER_API_KEY to .env</div>`
    else{
      html+='<div class="w-grid">'
      d.forecast.forEach(f=>{
        html+=`<div class="w-card" style="${f.warning?'border-color:#92400e':''}">
          <div style="font-size:.73rem;color:#64748b">${f.date}</div>
          <div style="font-size:1.05rem;font-weight:700">${Math.round(f.temp_min)}°–${Math.round(f.temp_max)}°C</div>
          <div style="font-size:.73rem;color:#94a3b8">${f.conditions?.join(', ')||''}</div>
          ${f.warning?'<div style="font-size:.68rem;color:#fb923c;margin-top:5px">⚠️</div>':''}
        </div>`
      })
      html+='</div>'
    }
    html+=`<span class="raw-toggle" onclick="rawToggle('w')">{ } Raw JSON</span><div class="raw-json" id="rj-w">${JSON.stringify(d,null,2)}</div>`
    showResult('wr',html)
  }catch(e){
    showResult('wr',meta(false,Date.now()-t0)+`<div class="warn-banner">${JSON.stringify(e.detail||e,null,2)}</div>`)
  }finally{setLoad('wb','wi',false,'⛅ Forecast')}
}
