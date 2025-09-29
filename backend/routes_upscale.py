from fastapi import APIRouter, HTTPException

router = APIRouter()

@router.post("/upscale")
async def upscale_stub():
    # Placeholder — implement later (AWS/Replicate/local Real-ESRGAN)
    raise HTTPException(status_code=501, detail="Upscaler not implemented yet. This endpoint is reserved for future use.")
