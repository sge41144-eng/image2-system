import base64
import os
import time
import uuid
from contextlib import ExitStack
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from openai import OpenAI


BASE_DIR = Path(__file__).resolve().parent
GENERATED_DIR = BASE_DIR / "generated"
UPLOADS_DIR = BASE_DIR / "uploads"

GENERATED_DIR.mkdir(exist_ok=True)
UPLOADS_DIR.mkdir(exist_ok=True)

load_dotenv(BASE_DIR / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
OPENAI_TEXT_BASE_URL = os.getenv("OPENAI_TEXT_BASE_URL", OPENAI_BASE_URL)
OPENAI_IMAGE_BASE_URL = os.getenv("OPENAI_IMAGE_BASE_URL", OPENAI_BASE_URL)
IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-2")
IMAGE_QUALITY = os.getenv("OPENAI_IMAGE_QUALITY", "medium")

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY is missing. Please set it in backend/.env")

image_client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_IMAGE_BASE_URL)

app = FastAPI(title="LAN AI Image Generator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/generated", StaticFiles(directory=GENERATED_DIR), name="generated")

RESOLUTION_PRESETS = {
    "auto": {"label": "自动", "size": None, "quality": IMAGE_QUALITY},
    "standard": {"label": "标准", "size": "1024x1024", "quality": "medium"},
    "high": {"label": "高清", "size": "1536x1536", "quality": "high"},
    "ultra": {"label": "超清", "size": "2048x2048", "quality": "high"},
}

ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/generate")
async def generate_image(
    request: Request,
    requirement: str = Form(...),
    resolution_preset: str = Form("auto"),
    product_images: Optional[list[UploadFile]] = File(None),
) -> dict:
    started_at = time.perf_counter()
    user_text = requirement.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="请输入生图需求")

    if resolution_preset not in RESOLUTION_PRESETS:
        raise HTTPException(status_code=400, detail="不支持的画质分辨率")

    upload_paths = []
    for product_image in product_images or []:
        if not product_image.filename:
            continue

        if product_image.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=400, detail="产品参考图只支持 PNG、JPG、WebP")

        suffix = Path(product_image.filename).suffix.lower() or ".png"
        upload_path = UPLOADS_DIR / f"{uuid.uuid4().hex}{suffix}"
        upload_path.write_bytes(await product_image.read())
        upload_paths.append(upload_path)

    final_prompt = user_text
    resolution = RESOLUTION_PRESETS[resolution_preset]

    image_base64 = call_image_model(
        final_prompt,
        resolution["size"],
        resolution["quality"],
        upload_paths,
    )

    filename = f"{uuid.uuid4().hex}.png"
    output_path = GENERATED_DIR / filename
    output_path.write_bytes(base64.b64decode(image_base64))

    image_url = str(request.base_url).rstrip("/") + f"/generated/{filename}"

    return {
        "image_url": image_url,
        "filename": filename,
        "final_prompt": final_prompt,
        "resolution_preset": resolution_preset,
        "resolution_label": resolution["label"],
        "size": resolution["size"] or "auto",
        "quality": resolution["quality"],
        "reference_count": len(upload_paths),
        "elapsed_seconds": round(time.perf_counter() - started_at, 2),
    }


def call_image_model(
    prompt: str,
    size: Optional[str],
    quality: str,
    reference_image_paths: list[Path],
) -> str:
    try:
        image_params = {
            "model": IMAGE_MODEL,
            "prompt": prompt,
            "quality": quality,
        }
        if size:
            image_params["size"] = size

        if reference_image_paths:
            with ExitStack() as stack:
                image_files = [
                    stack.enter_context(reference_image_path.open("rb"))
                    for reference_image_path in reference_image_paths
                ]
                image_params["image"] = image_files
                result = image_client.images.edit(
                    **image_params,
                )
        else:
            result = image_client.images.generate(
                **image_params,
            )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"图片生成失败：{exc}") from exc

    if not result.data or not result.data[0].b64_json:
        raise HTTPException(status_code=502, detail="图片模型没有返回图片数据")

    return result.data[0].b64_json
