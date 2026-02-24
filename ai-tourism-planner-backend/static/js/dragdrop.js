function initDragAndDrop(){
  if(!_customizeEnabled)return
  document.querySelectorAll('.stop-card').forEach(card=>{
    card.setAttribute('draggable','true')
    card.classList.add('customizable')
    card.removeEventListener('dragstart',handleStopDragStart)
    card.removeEventListener('dragover',handleStopDragOver)
    card.removeEventListener('dragend',handleStopDragEnd)
    card.removeEventListener('drop',handleStopDrop)
    card.addEventListener('dragstart',handleStopDragStart)
    card.addEventListener('dragover',handleStopDragOver)
    card.addEventListener('dragend',handleStopDragEnd)
    card.addEventListener('drop',handleStopDrop)
  })
}

function handleStopDragStart(e){
  _draggedCard=e.currentTarget
  _draggedCard.classList.add('dragging')
  e.dataTransfer.effectAllowed='move'
  e.dataTransfer.setData('text/plain','move')
}
function handleStopDragOver(e){
  e.preventDefault()
  if(!_draggedCard)return
  const target=e.currentTarget
  if(target===_draggedCard||!target.classList.contains('stop-card'))return
  const rect=target.getBoundingClientRect()
  const container=target.parentNode
  container.querySelectorAll('.stop-card').forEach(c=>c.classList.remove('drop-target'))
  target.classList.add('drop-target')
  if(e.clientY-rect.top<rect.height/2){
    container.insertBefore(_draggedCard,target)
  }else{
    container.insertBefore(_draggedCard,target.nextSibling)
  }
}
function handleStopDrop(e){ e.preventDefault() }
function handleStopDragEnd(){
  if(_draggedCard)_draggedCard.classList.remove('dragging')
  document.querySelectorAll('.stop-card.drop-target').forEach(c=>c.classList.remove('drop-target'))
  _draggedCard=null
  _customizeDirty=true
  document.getElementById('saved-id').textContent=`⚠️ Unsaved changes — ${_lastSavedId}`
}
