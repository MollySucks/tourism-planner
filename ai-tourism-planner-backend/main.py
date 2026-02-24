from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from routes import itinerary, places, weather, hotels
import logging, time, os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger  = logging.getLogger(__name__)
APP_ENV = os.getenv("APP_ENV", "development")

app = FastAPI(
    title="AI Tourism Planner API",
    description="Backend API for AI-powered tourism itinerary planning.",
    version="2.6.0",
)

# ── CORS ──────────────────────────────────────────────────────
if APP_ENV == "development":
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"], allow_credentials=False,
        allow_methods=["*"], allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000",
                       "https://ai-tourism-planner.vercel.app"],
        allow_credentials=True,
        allow_methods=["*"], allow_headers=["*"],
    )

# ── Middleware ─────────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start    = time.time()
    response = await call_next(request)
    ms       = round((time.time() - start) * 1000, 2)
    logger.info(f"{request.method} {request.url.path} → {response.status_code} ({ms}ms)")
    return response

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}")
    return JSONResponse(status_code=500,
        content={"success": False, "error": "Internal server error", "detail": str(exc)})

# ── API Routers ────────────────────────────────────────────────
app.include_router(itinerary.router, prefix="/api/itinerary", tags=["Itinerary"])
app.include_router(places.router,    prefix="/api/places",    tags=["Places"])
app.include_router(weather.router,   prefix="/api/weather",   tags=["Weather"])
app.include_router(hotels.router,    prefix="/api/hotels",    tags=["Hotels"])

# ── Health ─────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
async def root():
    return {"message": "AI Tourism Planner API 🗺️", "version": "2.6.0",
            "docs": "/docs", "test_ui": "/test"}

@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "version": "2.6.0",
            "llm": "groq/llama-3.3-70b-versatile", "env": APP_ENV}

# ── Frontend routes — MUST be before app.mount ────────────────
@app.get("/test", tags=["Test"], include_in_schema=False)
async def serve_test_frontend():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_frontend.html")
    return FileResponse(path, media_type="text/html")

@app.get("/hotels", tags=["Test"], include_in_schema=False)
async def serve_hotels_frontend():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotels.html")
    if not os.path.exists(path):
        return JSONResponse(status_code=404,
            content={"error": f"hotels.html not found at {path}"})
    return FileResponse(path, media_type="text/html")

# ── Startup ────────────────────────────────────────────────────
@app.on_event("startup")
async def on_startup():
    logger.info(f"AI Tourism Planner API v2.6.0 🚀 [{APP_ENV}]")
    logger.info("Test UI:   http://localhost:8000/test")
    logger.info("Hotels UI: http://localhost:8000/hotels")
    logger.info("API Docs:  http://localhost:8000/docs")

# ── Static — MUST be absolutely last ──────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")