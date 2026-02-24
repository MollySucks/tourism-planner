// ── Global state shared across all JS modules ─────────────────
const BASE = ''
const SLOT_ICONS  = {morning:'🌅',afternoon:'☀️',evening:'🌇',night:'🌙'}
const SLOT_COLORS = {morning:'fbbf24',afternoon:'34d399',evening:'f97316',night:'a78bfa'}

let _lastItinerary    = null
let _lastSavedId      = null
let _customizeEnabled = false
let _customizeDirty   = false
let _swapTargetCard   = null
let _swapTargetStop   = null
let _draggedCard      = null

// Feature 1 & 2 tracking
let _deletedPlaces = []
let _addedPlaces   = []
