from contextlib import asynccontextmanager
import logging
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.database import init_db
from app.routes.jobs import router as jobs_router
from app.routes.sources import router as sources_router
from app.routes.stream import router as stream_router
from app.routes.outreach import router as outreach_router
from app.services.poller import start_background_poller, stop_background_poller

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("jobh.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Initialize SQLite tables, FTS5 triggers, and seed sources
    logger.info("Initializing jobh database...")
    await init_db()

    # 2. Launch background poller loop
    logger.info("Starting background poller...")
    start_background_poller()

    yield

    # 3. Clean shutdown of background task
    logger.info("Shutting down background poller...")
    stop_background_poller()


app = FastAPI(
    title="jobh - Real-Time Intern & Fresher Tech Job Portal",
    description="Low-latency job & internship aggregator for 3rd/4th year CSE/ECE/AI students and freshers",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for local frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(jobs_router)
app.include_router(stream_router)
app.include_router(sources_router)
app.include_router(outreach_router)

# Mount frontend production build if present
frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists() and (frontend_dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file_path = frontend_dist / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(frontend_dist / "index.html"))
