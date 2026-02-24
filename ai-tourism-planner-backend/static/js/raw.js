async function rawReq(){
  const m=document.getElementById('rm').value
  const e=document.getElementById('re').value.trim()
  const b=document.getElementById('rb').value.trim()
  const rawUid=document.getElementById('raw-uid').value.trim()
  setLoad('rawb','rawi',true);const t0=Date.now()
  try{
    const opts={method:m,headers:{}}
    if(rawUid)opts.headers['X-User-Id']=rawUid
    if(['POST','PUT','PATCH'].includes(m)&&b){opts.headers['Content-Type']='application/json';opts.body=b}
    const r=await fetch(BASE+e,opts);const d=await r.json();const ms=Date.now()-t0
    let html=meta(r.ok,ms,`<span class="badge info">HTTP ${r.status}</span>`)
    html+=`<div class="raw-json" style="display:block">${JSON.stringify(d,null,2)}</div>`
    showResult('rawr',html)
  }catch(e2){
    showResult('rawr',meta(false,Date.now()-t0)+`<div class="warn-banner">${e2.message}</div>`)
  }finally{setLoad('rawb','rawi',false,'🚀 Send')}
}
