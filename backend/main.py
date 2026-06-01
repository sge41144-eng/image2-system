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
TEXT_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-5.5")
IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-2")
IMAGE_QUALITY = os.getenv("OPENAI_IMAGE_QUALITY", "medium")

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY is missing. Please set it in backend/.env")

text_client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_TEXT_BASE_URL)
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

SIZE_BY_RATIO = {
    "1:1": "1024x1024",
    "3:4": "960x1280",
    "9:16": "1152x2048",
}

ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/generate")
async def generate_image(
    request: Request,
    requirement: str = Form(...),
    ratio: str = Form(...),
    product_images: Optional[list[UploadFile]] = File(None),
) -> dict:
    started_at = time.perf_counter()
    user_text = requirement.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="请输入生图需求")

    if ratio not in SIZE_BY_RATIO:
        raise HTTPException(status_code=400, detail="不支持的图片比例")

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

    image_base64 = call_image_model(final_prompt, SIZE_BY_RATIO[ratio], upload_paths)

    filename = f"{uuid.uuid4().hex}.png"
    output_path = GENERATED_DIR / filename
    output_path.write_bytes(base64.b64decode(image_base64))

    image_url = str(request.base_url).rstrip("/") + f"/generated/{filename}"

    return {
        "image_url": image_url,
        "filename": filename,
        "final_prompt": final_prompt,
        "ratio": ratio,
        "size": SIZE_BY_RATIO[ratio],
        "reference_count": len(upload_paths),
        "elapsed_seconds": round(time.perf_counter() - started_at, 2),
    }


def rewrite_prompt(user_text: str, ratio: str, reference_count: int) -> str:
    if reference_count:
        reference_note = (
            f"The user uploaded {reference_count} reference image(s). Treat them as visual inputs. "
            "If the request mentions a layout/template image and product images, use the template image "
            "for composition and arrange all product images into one final image. Preserve each product's "
            "key visual identity, shape, material, color, logo placement, and important details."
        )
    else:
        reference_note = "No reference image was provided."

    response = text_client.chat.completions.create(
        model=TEXT_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a professional commercial image prompt engineer. "
                    "Rewrite the user's Chinese image request into a polished English prompt for gpt-image-2. "
                    "Focus on subject, composition, camera, lighting, background, style, materials, "
                    "brand/product presentation, and image quality. "
                    "Return only the final prompt, without Markdown, labels, or explanations."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"User request: {user_text}\n"
                    f"Aspect ratio: {ratio}\n"
                    f"Reference image: {reference_note}"
                ),
            },
        ],
    )

    prompt = response.choices[0].message.content.strip() if response.choices else ""
    if not prompt:
        raise HTTPException(status_code=502, detail="文本模型没有返回 prompt")

    return prompt


def call_image_model(prompt: str, size: str, reference_image_paths: list[Path]) -> str:
    try:
        if reference_image_paths:
            with ExitStack() as stack:
                image_files = [
                    stack.enter_context(reference_image_path.open("rb"))
                    for reference_image_path in reference_image_paths
                ]
                result = image_client.images.edit(
                    model=IMAGE_MODEL,
                    image=image_files,
                    prompt=prompt,
                    size=size,
                    quality=IMAGE_QUALITY,
                )
        else:
            result = image_client.images.generate(
                model=IMAGE_MODEL,
                prompt=prompt,
                size=size,
                quality=IMAGE_QUALITY,
            )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"图片生成失败：{exc}") from exc

    if not result.data or not result.data[0].b64_json:
        raise HTTPException(status_code=502, detail="图片模型没有返回图片数据")

    return result.data[0].b64_json
