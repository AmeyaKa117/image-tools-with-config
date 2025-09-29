from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Header
from fastapi.responses import JSONResponse
from PIL import Image
from io import BytesIO
import os, uuid, datetime, json

from google import genai

router = APIRouter()

BASE_DIR = os.path.dirname(__file__)
STORAGE_ROOT = os.getenv("STORAGE_ROOT", os.path.abspath(os.path.join(BASE_DIR, "storage")))
ASSETS_DIR = os.path.join(STORAGE_ROOT, "assets")
OUTPUTS_DIR = os.path.join(STORAGE_ROOT, "outputs")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")


def load_config_key():
    try:
        with open(CONFIG_PATH, "r") as f:
            cfg = json.load(f)
            return cfg.get("GOOGLE_API_KEY") or cfg.get("GEMINI_API_KEY")
    except Exception:
        return None

def load_model_id():
    try:
        with open(CONFIG_PATH, "r") as f:
            cfg = json.load(f)
            if cfg.get("GEMINI_IMAGE_MODEL"):
                return cfg["GEMINI_IMAGE_MODEL"]
    except Exception:
        pass
    return os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image-preview")

def _expected_client_key():
    # API key the *frontend* must send (X-Api-Key)
    try:
        with open(CONFIG_PATH, "r") as f:
            cfg = json.load(f)
            return cfg.get("PUBLIC_API_KEY") or os.getenv("PUBLIC_API_KEY")
    except Exception:
        return os.getenv("PUBLIC_API_KEY")

def _require_client_key(v):
    expected = _expected_client_key()
    # If a key is configured, enforce it. If not configured, leave the endpoint open
    if expected and v != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")

def get_client(header_key: str | None):
    key = header_key or load_config_key() or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not key:
        raise HTTPException(status_code=500, detail="No API key configured. Provide X-Gemini-Key header or set backend/config.json (GOOGLE_API_KEY).")
    return genai.Client(api_key=key)


def _fix_orientation(pil_img: Image.Image) -> Image.Image:
    try:
        exif = pil_img.getexif()
        if exif and 274 in exif:
            orientation = exif.get(274)
            if orientation == 2:
                pil_img = pil_img.transpose(Image.FLIP_LEFT_RIGHT)
            elif orientation == 3:
                pil_img = pil_img.rotate(180, expand=True)
            elif orientation == 4:
                pil_img = pil_img.transpose(Image.FLIP_TOP_BOTTOM)
            elif orientation == 5:
                pil_img = pil_img.transpose(Image.FLIP_LEFT_RIGHT).rotate(90, expand=True)
            elif orientation == 6:
                pil_img = pil_img.rotate(270, expand=True)
            elif orientation == 7:
                pil_img = pil_img.transpose(Image.FLIP_LEFT_RIGHT).rotate(270, expand=True)
            elif orientation == 8:
                pil_img = pil_img.rotate(90, expand=True)
    except Exception:
        pass
    return pil_img

def _save_asset(upload: UploadFile) -> str:
    today = datetime.datetime.utcnow()
    y, m = today.strftime("%Y"), today.strftime("%m")
    subdir = os.path.join(ASSETS_DIR, y, m)
    os.makedirs(subdir, exist_ok=True)
    asset_id = f"asset_{uuid.uuid4().hex}"
    _, ext = os.path.splitext(upload.filename or "")
    ext = ext.lower() if ext else ".bin"
    path = os.path.join(subdir, f"{asset_id}{ext}")
    data = upload.file.read()
    with open(path, "wb") as f:
        f.write(data)
    upload.file.seek(0)
    return path

def _first_image_from_gemini(resp) -> bytes:
    for cand in getattr(resp, "candidates", []) or []:
        parts = getattr(getattr(cand, "content", None), "parts", None) or []
        for p in parts:
            if hasattr(p, "inline_data") and getattr(p.inline_data, "data", None):
                return p.inline_data.data
    raise HTTPException(status_code=502, detail="No image returned by model.")

@router.post("/edit")
async def edit_image(
    file: UploadFile = File(...),
    prompt: str = Form(...),
    x_gemini_key: str | None = Header(default=None, alias="X-Gemini-Key"),
    x_api_key: str | None = Header(default=None, alias="X-Api-Key")
):
    
    _require_client_key(x_api_key)

    
    _save_asset(file)

    
    raw = file.file.read()
    file.file.seek(0)
    try:
        img = Image.open(BytesIO(raw))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image file.")
    img = _fix_orientation(img)

    # call Gemini
    client = get_client(x_gemini_key)
    model_id = load_model_id()
    try:
        resp = client.models.generate_content(
            model=model_id,
            contents=[img, prompt],
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Gemini call failed: {e}")

    out_bytes = _first_image_from_gemini(resp)

    
    today = datetime.datetime.utcnow()
    y, m = today.strftime("%Y"), today.strftime("%m")
    out_dir = os.path.join(OUTPUTS_DIR, y, m)
    os.makedirs(out_dir, exist_ok=True)
    output_id = f"out_{uuid.uuid4().hex}"
    out_path = os.path.join(out_dir, f"{output_id}.png")
    with open(out_path, "wb") as f:
        f.write(out_bytes)

    url = f"/files/outputs/{y}/{m}/{output_id}.png"
    return JSONResponse({"output_id": output_id, "media_type": "image/png", "url": url})


@router.post("/enhance")
async def enhance_image(
    file: UploadFile = File(...),
    prompt: str = Form(...),
    x_gemini_key: str | None = Header(default=None, alias="X-Gemini-Key"),
    x_api_key: str | None = Header(default=None, alias="X-Api-Key")
):
    return await edit_image(file=file, prompt=prompt, x_gemini_key=x_gemini_key, x_api_key=x_api_key)  # type: ignore

