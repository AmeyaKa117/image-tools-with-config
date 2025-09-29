from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import os

from .routes_edit import router as edit_router
from .routes_merge import router as merge_router
from .routes_upscale import router as upscale_router

# --- storage dirs (folders on disk) ---
STORAGE_ROOT = os.getenv(
    "STORAGE_ROOT",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "storage")),
)
ASSETS_DIR = os.path.join(STORAGE_ROOT, "assets")
OUTPUTS_DIR = os.path.join(STORAGE_ROOT, "outputs")
os.makedirs(ASSETS_DIR, exist_ok=True)
os.makedirs(OUTPUTS_DIR, exist_ok=True)

app = FastAPI(title="Image Edit/Merge Minimal API")

# CORS (open for prototype)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated files at /files
app.mount("/files", StaticFiles(directory=STORAGE_ROOT), name="files")

# API routes
app.include_router(edit_router, prefix="/v1")
app.include_router(merge_router, prefix="/v1")
app.include_router(upscale_router, prefix="/v1")

# ---- FRONTEND ----
FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "frontend")
)
print(f"[ui] Serving frontend from: {FRONTEND_DIR}")

# If you add extra assets later (css/js/images), they’ll be available under /ui/*
# Example: /ui/styles.css
app.mount("/ui", StaticFiles(directory=FRONTEND_DIR), name="ui")

# Serve index.html at "/" with no-cache headers to avoid stale 304s
@app.get("/", include_in_schema=False)
def root():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(
            index_path,
            headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
        )
    return JSONResponse(
        {
            "ok": True,
            "message": "UI not found. Put frontend/index.html in ../frontend or open /docs",
        }
    )
