from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Depends, status
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import timedelta, datetime
import requests
import base64
import os
from typing import Optional, List
import asyncio
import time

# Import our modules
from database import get_db, create_tables, User, ChatSession, ChatMessage, DATABASE_CONNECTED
from auth import (
    authenticate_user, create_access_token, get_password_hash, 
    get_current_active_user, ACCESS_TOKEN_EXPIRE_MINUTES
)
from schemas import (
    UserCreate, UserLogin, Token, ChatSessionCreate, ChatMessageCreate,
    ChatSession as ChatSessionSchema, ChatMessage as ChatMessageSchema,
    ChatSessionWithMessages, UserResponse, LLMEnhanceRequest, LLMChatRequest
)

app = FastAPI(title="Vizzy Chat", description="Conversational Visual Content Creation")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create database tables on startup
@app.on_event("startup")
def startup_event():
    create_tables()
    if DATABASE_CONNECTED:
        print("🚀 Vizzy Chat started with database support")
    else:
        print("🚀 Vizzy Chat started in demo mode (no database)")

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Image Generation Directories
GENERATED_DIR = os.path.join(os.path.dirname(__file__), "static", "generated")
os.makedirs(GENERATED_DIR, exist_ok=True)

# API Configurations from environment
FREEPIK_API_KEY = os.getenv("FREEPIK_API_KEY", "")
FREEPIK_BASE_URL = "https://api.freepik.com/v1"

STABILITY_API_KEY = os.getenv("STABILITY_API_KEY", "sk-xyRbXjVi10Po2f8qfkAf9omP1pV7S8KcTQyP18dkfYUXspEL")
STABILITY_BASE_URL = "https://api.stability.ai"

import re
import urllib.parse
import random
import uuid
import io
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

# Allowed dimensions for SDXL 1.0
SDXL_DIMENSIONS = [
    (1024, 1024),
    (1152, 896),
    (1216, 832),
    (1344, 768),
    (1536, 640),
    (640, 1536),
    (768, 1344),
    (832, 1216),
    (896, 1152)
]

STYLE_PRESETS = {
    "realistic": {
        "tag": "photorealistic, hyperrealistic, 8k resolution, cinematic lighting, masterpiece, sharp focus, 35mm photograph, ultra-detailed texture",
        "negative": "blurry, low quality, deformed, disfigured, distorted, bad anatomy, artifacts, watermark, signature, cartoon, oversaturated"
    },
    "artistic": {
        "tag": "painterly masterpiece, expressive oil painting on canvas, vibrant brushstrokes, rich color palette, textured fine art, gallery artwork",
        "negative": "photograph, photorealistic, blurry, low quality, bad composition, watermark, text"
    },
    "cartoon": {
        "tag": "3D animated feature film style, Pixar Disney inspired, clean vibrant textures, volumetric studio lighting, colorful, expressive character design",
        "negative": "photorealistic, gritty, eerie, dark, low quality, deformed, watermark, grainy"
    },
    "abstract": {
        "tag": "abstract modern art, geometric harmony, dynamic shapes, vibrant color gradients, surreal fine art composition, 8k render, high contrast",
        "negative": "photograph, mundane, text, watermark, blurry, low resolution, artifacts"
    },
    "vintage": {
        "tag": "vintage 1970s film photograph, retro aesthetic, warm nostalgic tones, authentic film grain, polaroid color balance, classic timeless style",
        "negative": "modern digital, CGI, oversaturated, blurry, bad anatomy, watermark, text"
    },
    "portrait": {
        "tag": "professional studio portrait photograph, 85mm portrait lens, elegant bokeh depth of field, sharp facial features, dramatic rim lighting",
        "negative": "deformed eyes, distorted face, extra limbs, bad anatomy, blurry, low quality, cartoon, flat lighting"
    }
}

def prepare_image_for_sdxl(image_bytes: bytes) -> bytes:
    """Resize and convert any input image to match Stability SDXL required aspect ratio and dimensions."""
    try:
        image = Image.open(io.BytesIO(image_bytes))
        if image.mode != "RGB":
            image = image.convert("RGB")
        w, h = image.size
        aspect_ratio = w / h
        best_dim = min(SDXL_DIMENSIONS, key=lambda dim: abs((dim[0] / dim[1]) - aspect_ratio))
        resized = image.resize(best_dim, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG")
        return buf.getvalue()
    except Exception as e:
        print(f"⚠️ Image preparation warning: {e}, using default fallback image")
        fallback_im = Image.new("RGB", (1024, 1024), color=(30, 40, 60))
        buf = io.BytesIO()
        fallback_im.save(buf, format="PNG")
        return buf.getvalue()

def save_generated_image_bytes(img_bytes: bytes, prefix: str = "art") -> str:
    """Save image bytes to static/generated/ and return clean static URL."""
    filename = f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:6]}.png"
    filepath = os.path.join(GENERATED_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(img_bytes)
    return f"/static/generated/{filename}"

class PollinationsAPI:
    """Pollinations.ai Text-to-Image Engine + OpenCV/PIL Prompt-Aware Image-to-Image Engine"""

    def __init__(self):
        self._rate_lock = asyncio.Lock()

    def _build_prompt(self, prompt: str, style: str = "realistic") -> tuple[str, str]:
        clean_p = re.sub(r'[^a-zA-Z0-9\s,.\'-]', ' ', prompt or "").strip()
        clean_p = re.sub(r'\s+', ' ', clean_p)
        if not clean_p:
            clean_p = "visual art masterpiece"
        # Preserve longer LLM-enhanced prompts without excessive truncation
        clean_p = clean_p[:240]

        short_style_tags = {
            "realistic": "photorealistic, 8k, sharp focus, cinematic lighting",
            "artistic": "expressive oil painting, rich brushstrokes, fine art",
            "cartoon": "3D animated Pixar style, vibrant colors, clean rendering",
            "abstract": "abstract modern art, dynamic shapes, vibrant colors",
            "vintage": "vintage 1970s film photo, warm retro tones, film grain",
            "portrait": "studio portrait photography, 85mm lens, bokeh"
        }
        tag = short_style_tags.get(style, short_style_tags["realistic"])
        # Avoid bloating an already long enhanced prompt
        full_prompt = clean_p if len(clean_p) > 150 else f"{clean_p}, {tag}"
        return clean_p, full_prompt

    async def fetch_image_bytes(self, prompt: str, style: str = "realistic", seed: Optional[int] = None) -> tuple[bytes, str]:
        """Fetch real AI-generated image bytes from Pollinations, respecting rate limits cleanly."""
        _, full_prompt = self._build_prompt(prompt, style)
        encoded_prompt = urllib.parse.quote(full_prompt)
        used_seed = seed if seed is not None else random.randint(1000, 99999)

        endpoints = [
            f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024&seed={used_seed}&nologo=true",
            f"https://pollinations.ai/p/{encoded_prompt}?width=1024&height=1024&seed={used_seed}&nologo=true",
        ]
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "image/*"
        }

        async with self._rate_lock:
            last_error = "Unknown error"
            total_waited = 0
            max_attempts = 4

            for attempt in range(max_attempts):
                url = endpoints[attempt % len(endpoints)]
                try:
                    print(f"🌺 Fetching Pollinations AI image (attempt {attempt + 1}/{max_attempts}): '{full_prompt[:80]}'...")
                    res = await asyncio.to_thread(requests.get, url, headers=headers, timeout=45)
                    ct = res.headers.get("content-type", "")

                    if res.status_code == 200 and len(res.content) > 5000 and "image" in ct:
                        # Verify bytes decode as a real image
                        with Image.open(io.BytesIO(res.content)) as im:
                            im.verify()
                        print(f"✅ Pollinations AI image fetched ({len(res.content)} bytes, {ct})")
                        return res.content, ct

                    if res.status_code in (402, 429, 503):
                        retry_hdr = res.headers.get("Retry-After")
                        wait_sec = 12 if res.status_code == 503 else 45
                        if retry_hdr and retry_hdr.isdigit():
                            wait_sec = int(retry_hdr) + 1
                        wait_sec = max(2, min(wait_sec, 50))
                        last_error = f"Rate limited ({res.status_code})"
                        if total_waited + wait_sec <= 65 and attempt < max_attempts - 1:
                            print(f"⏳ Pollinations {res.status_code}; waiting {wait_sec}s before retry...")
                            await asyncio.sleep(wait_sec)
                            total_waited += wait_sec
                            continue
                    else:
                        last_error = f"HTTP {res.status_code}"
                        print(f"⚠️ Pollinations status {res.status_code}: {res.text[:160]}")
                except Exception as e:
                    last_error = str(e)
                    print(f"⚠️ Pollinations fetch exception on attempt {attempt + 1}: {e}")
                    if attempt < max_attempts - 1:
                        await asyncio.sleep(2)

            raise RuntimeError(f"AI image generator is temporarily busy ({last_error}). Please try again in a few seconds.")

    async def text_to_image(self, prompt: str, style: str = "realistic"):
        img_bytes, _ = await self.fetch_image_bytes(prompt, style)
        # Normalize to PNG so saved static asset is always valid PNG
        with Image.open(io.BytesIO(img_bytes)) as im:
            rgb = im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="PNG")
            png_bytes = buf.getvalue()
        saved_url = save_generated_image_bytes(png_bytes, prefix="pollinations")
        print(f"✅ Pollinations AI image saved successfully: {saved_url}")
        return {
            "data": {
                "generated": [saved_url],
                "status": "COMPLETED"
            }
        }

    @staticmethod
    def _quantize_colors_kmeans(bgr: np.ndarray, k: int = 10) -> np.ndarray:
        h, w = bgr.shape[:2]
        scale = min(1.0, 480.0 / max(h, w))
        small = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
        data = np.float32(small).reshape((-1, 3))
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 12, 1.0)
        _, _, centers = cv2.kmeans(data, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
        centers_u8 = np.uint8(centers)
        # Assign every full-res pixel to its nearest cluster center
        full_flat = np.float32(bgr).reshape((-1, 3))
        dists = np.sum((full_flat[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(dists, axis=1)
        return centers_u8[labels].reshape(bgr.shape)

    @staticmethod
    def _adjust_saturation_brightness(bgr: np.ndarray, sat_mult: float = 1.0, val_mult: float = 1.0) -> np.ndarray:
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * sat_mult, 0, 255)
        hsv[:, :, 2] = np.clip(hsv[:, :, 2] * val_mult, 0, 255)
        return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

    @staticmethod
    def _apply_vignette(bgr: np.ndarray, strength: float = 0.45) -> np.ndarray:
        h, w = bgr.shape[:2]
        y, x = np.ogrid[:h, :w]
        cx, cy = w / 2.0, h / 2.0
        dist = np.sqrt(((x - cx) / max(cx, 1.0)) ** 2 + ((y - cy) / max(cy, 1.0)) ** 2)
        mask = np.clip(1.0 - strength * (dist ** 2) * 0.65, 0.25, 1.0)[..., None]
        return np.clip(bgr.astype(np.float32) * mask, 0, 255).astype(np.uint8)

    def _apply_style_cv(self, bgr: np.ndarray, style: str) -> np.ndarray:
        h, w = bgr.shape[:2]
        if style == "cartoon":
            # Smooth cel regions via downscaled bilateral filtering + color quantization + crisp ink edges
            small = cv2.pyrDown(bgr) if min(h, w) > 256 else bgr.copy()
            for _ in range(4):
                small = cv2.bilateralFilter(small, d=9, sigmaColor=65, sigmaSpace=65)
            smooth = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
            quantized = self._quantize_colors_kmeans(smooth, k=12)
            quantized = self._adjust_saturation_brightness(quantized, sat_mult=1.28, val_mult=1.04)

            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            gray_blur = cv2.medianBlur(gray, 5)
            edges = cv2.adaptiveThreshold(
                gray_blur, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, blockSize=9, C=5
            )
            edges_bgr = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
            return cv2.bitwise_and(quantized, edges_bgr)

        if style == "artistic":
            # Painterly oil-on-canvas look using OpenCV non-photorealistic stylization
            styled = cv2.stylization(bgr, sigma_s=60, sigma_r=0.42)
            styled = cv2.detailEnhance(styled, sigma_s=10, sigma_r=0.18)
            return self._adjust_saturation_brightness(styled, sat_mult=1.22, val_mult=1.02)

        if style == "vintage":
            # 1970s retro film color grading + soft fade + fine film grain + vignette
            f = bgr.astype(np.float32) / 255.0
            b, g, r = f[:, :, 0], f[:, :, 1], f[:, :, 2]
            r_new = np.clip(r * 1.08 + 0.05, 0.04, 1.0)
            g_new = np.clip(g * 1.01 + 0.02, 0.03, 0.98)
            b_new = np.clip(b * 0.84 + 0.06, 0.05, 0.92)
            graded = (np.stack([b_new, g_new, r_new], axis=-1) * 255.0).astype(np.uint8)
            graded = self._adjust_saturation_brightness(graded, sat_mult=0.82, val_mult=1.0)
            rng = np.random.default_rng(42)
            grain = rng.normal(0, 7.0, graded.shape).astype(np.float32)
            grained = np.clip(graded.astype(np.float32) + grain, 0, 255).astype(np.uint8)
            return self._apply_vignette(grained, strength=0.55)

        if style == "abstract":
            # Bold pop-art color-block simplification with crisp contours
            ep = cv2.edgePreservingFilter(bgr, flags=1, sigma_s=60, sigma_r=0.45)
            blocks = self._quantize_colors_kmeans(ep, k=6)
            blocks = self._adjust_saturation_brightness(blocks, sat_mult=1.45, val_mult=1.05)
            gray = cv2.cvtColor(ep, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 80, 180)
            edges = cv2.dilate(edges, np.ones((2, 2), np.uint8), iterations=1)
            blocks[edges > 0] = [20, 15, 35]
            return blocks

        if style == "portrait":
            # Studio clarity on foreground + soft radial depth-of-field bokeh
            enhanced = cv2.detailEnhance(bgr, sigma_s=10, sigma_r=0.15)
            lab = cv2.cvtColor(enhanced, cv2.COLOR_BGR2LAB)
            l_ch, a_ch, b_ch = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
            l_ch = clahe.apply(l_ch)
            fg = cv2.cvtColor(cv2.merge([l_ch, a_ch, b_ch]), cv2.COLOR_LAB2BGR)

            ksize = max(15, (min(h, w) // 24) | 1)
            bg = cv2.GaussianBlur(bgr, (ksize, ksize), 0)
            y, x = np.ogrid[:h, :w]
            dist = np.sqrt(((x - w / 2.0) / max(w * 0.38, 1.0)) ** 2 + ((y - h * 0.45) / max(h * 0.42, 1.0)) ** 2)
            alpha = np.clip(1.0 - np.clip(dist - 0.35, 0.0, 1.0), 0.0, 1.0)[..., None]
            blended = np.clip(fg.astype(np.float32) * alpha + bg.astype(np.float32) * (1.0 - alpha), 0, 255).astype(np.uint8)
            return self._apply_vignette(blended, strength=0.3)

        # realistic (default): DSLR HDR local contrast & crispness
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_hdr = clahe.apply(l_ch)
        hdr = cv2.cvtColor(cv2.merge([l_hdr, a_ch, b_ch]), cv2.COLOR_LAB2BGR)
        detail = cv2.detailEnhance(hdr, sigma_s=10, sigma_r=0.12)
        blended = cv2.addWeighted(hdr, 0.55, detail, 0.45, 0)
        return self._adjust_saturation_brightness(blended, sat_mult=1.14, val_mult=1.02)

    def _apply_prompt_directives(self, bgr: np.ndarray, prompt: str, style: str) -> np.ndarray:
        """Apply prompt-driven visual transformations cleanly on top of the styled input image."""
        p = (prompt or "").lower()
        out = bgr

        # Explicit style/medium overrides mentioned in prompt
        if any(k in p for k in ["pencil", "sketch", "charcoal", "line drawing"]):
            gray_sketch, color_sketch = cv2.pencilSketch(out, sigma_s=50, sigma_r=0.07, shade_factor=0.04)
            if any(k in p for k in ["color", "colour"]):
                out = color_sketch
            else:
                out = cv2.cvtColor(gray_sketch, cv2.COLOR_GRAY2BGR)
        elif any(k in p for k in ["watercolor", "watercolour", "aquarelle"]):
            out = cv2.stylization(out, sigma_s=80, sigma_r=0.35)
            out = self._adjust_saturation_brightness(out, sat_mult=1.15, val_mult=1.08)
        elif any(k in p for k in ["cartoon", "anime", "comic", "pixar", "animated"]) and style != "cartoon":
            out = self._apply_style_cv(out, "cartoon")
        elif any(k in p for k in ["oil paint", "painting", "impasto"]) and style != "artistic":
            out = self._apply_style_cv(out, "artistic")
        elif any(k in p for k in ["vintage", "retro", "old photo", "1970"]) and style != "vintage":
            out = self._apply_style_cv(out, "vintage")

        # Color grading & atmospheric modifiers
        if any(k in p for k in ["cyberpunk", "neon", "synthwave", "vaporwave", "futuristic"]):
            f = out.astype(np.float32) / 255.0
            lum = 0.299 * f[:, :, 2] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 0]
            # Deep violet/cyan shadows + electric magenta/pink highlights
            b_ch = np.clip(f[:, :, 0] * 1.15 + (1.0 - lum) * 0.22 + lum * 0.15, 0, 1)
            g_ch = np.clip(f[:, :, 1] * 0.78 + lum * 0.08, 0, 1)
            r_ch = np.clip(f[:, :, 2] * 1.18 + lum * 0.24, 0, 1)
            neon = (np.stack([b_ch, g_ch, r_ch], axis=-1) * 255.0).astype(np.uint8)
            glow = cv2.GaussianBlur(neon, (0, 0), sigmaX=12)
            out = cv2.addWeighted(neon, 0.78, glow, 0.30, 0)
            out = self._adjust_saturation_brightness(out, sat_mult=1.35, val_mult=1.04)
        elif any(k in p for k in ["black and white", "monochrome", "grayscale", "greyscale", "noir", "b&w"]):
            gray = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
            clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
            gray = clahe.apply(gray)
            out = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        elif any(k in p for k in ["sepia", "antique"]):
            kernel = np.array([[0.131, 0.534, 0.272],
                               [0.168, 0.686, 0.349],
                               [0.189, 0.769, 0.393]], dtype=np.float32)
            out = np.clip(cv2.transform(out.astype(np.float32), kernel), 0, 255).astype(np.uint8)
        elif any(k in p for k in ["sunset", "golden", "warm", "autumn", "sunlight", "fire"]):
            f = out.astype(np.float32)
            f[:, :, 2] = np.clip(f[:, :, 2] * 1.18 + 14, 0, 255)
            f[:, :, 1] = np.clip(f[:, :, 1] * 1.04 + 4, 0, 255)
            f[:, :, 0] = np.clip(f[:, :, 0] * 0.82, 0, 255)
            out = f.astype(np.uint8)
        elif any(k in p for k in ["winter", "cold", "ice", "icy", "moonlight", "blue", "night"]):
            f = out.astype(np.float32)
            f[:, :, 0] = np.clip(f[:, :, 0] * 1.22 + 12, 0, 255)
            f[:, :, 1] = np.clip(f[:, :, 1] * 1.02, 0, 255)
            f[:, :, 2] = np.clip(f[:, :, 2] * 0.80, 0, 255)
            if "night" in p or "moonlight" in p:
                f = f * 0.80
            out = np.clip(f, 0, 255).astype(np.uint8)

        if any(k in p for k in ["pixel", "8-bit", "8bit", "minecraft"]):
            h, w = out.shape[:2]
            px_w = max(32, w // 12)
            px_h = max(32, h // 12)
            tiny = cv2.resize(out, (px_w, px_h), interpolation=cv2.INTER_LINEAR)
            out = cv2.resize(tiny, (w, h), interpolation=cv2.INTER_NEAREST)

        if any(k in p for k in ["dreamy", "soft glow", "ethereal"]):
            glow = cv2.GaussianBlur(out, (0, 0), sigmaX=15)
            out = cv2.addWeighted(out, 0.7, glow, 0.35, 0)

        if any(k in p for k in ["mirror", "flip"]):
            out = cv2.flip(out, 1)

        return out

    async def image_to_image(self, image_data: bytes, prompt: str, style: str = "realistic"):
        """Transform uploaded image cleanly with OpenCV/PIL style & prompt pipelines (no unrelated overlays)."""
        try:
            image = Image.open(io.BytesIO(image_data))
            image = ImageOps.exif_transpose(image)
            if image.mode != "RGB":
                image = image.convert("RGB")

            # Cap working dimension to 1280px for fast, high-res output
            w, h = image.size
            max_dim = 1280
            if max(w, h) > max_dim:
                scale = max_dim / max(w, h)
                image = image.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)

            bgr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            styled_bgr = await asyncio.to_thread(self._apply_style_cv, bgr, style)
            final_bgr = await asyncio.to_thread(self._apply_prompt_directives, styled_bgr, prompt, style)

            final_rgb = cv2.cvtColor(final_bgr, cv2.COLOR_BGR2RGB)
            out_img = Image.fromarray(final_rgb)
            buf = io.BytesIO()
            out_img.save(buf, format="PNG")
            saved_url = save_generated_image_bytes(buf.getvalue(), prefix="transformed_art")
            print(f"✅ Transformed image saved successfully ({style}): {saved_url}")
            return {
                "data": {
                    "generated": [saved_url],
                    "status": "COMPLETED"
                }
            }
        except Exception as e:
            print(f"⚠️ Image transformation failed: {e}")
            raise RuntimeError(f"Failed to transform image: {e}")

pollinations_api = PollinationsAPI()

class StabilityAPI:
    """Stability AI SDXL 1.0 High-Definition Image Generation Engine"""
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.stability.ai"
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json"
        }
        self._exhausted_until = 0.0

    def _is_available(self) -> bool:
        return bool(self.api_key) and not self.api_key.startswith("sk-placeholder") and time.time() >= self._exhausted_until

    def _handle_balance_response(self, response):
        if response.status_code in (402, 429) and "balance" in response.text.lower():
            self._exhausted_until = time.time() + 600
        
    async def text_to_image(self, prompt: str, style: str = "realistic", user_type: str = "home") -> dict:
        """Generate high-definition image using Stability AI SDXL 1.0, falling back to Pollinations."""
        if not self._is_available():
            return await pollinations_api.text_to_image(prompt, style)

        url = f"{self.base_url}/v1/generation/stable-diffusion-xl-1024-v1-0/text-to-image"
        
        style_info = STYLE_PRESETS.get(style, STYLE_PRESETS["realistic"])
        business_tag = ", commercial product shoot, high production value" if user_type == "business" else ""
        positive_prompt = f"{prompt}, {style_info['tag']}{business_tag}"
        negative_prompt = style_info["negative"]
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        payload = {
            "text_prompts": [
                {"text": positive_prompt, "weight": 1.0},
                {"text": negative_prompt, "weight": -1.0}
            ],
            "cfg_scale": 7,
            "height": 1024,
            "width": 1024,
            "samples": 1,
            "steps": 25
        }
        
        try:
            print(f"🎨 Generating image via Stability AI SDXL: '{prompt}' (style: {style})...")
            response = await asyncio.to_thread(
                requests.post, url, headers=headers, json=payload, timeout=40
            )
            print(f"📊 Stability AI text-to-image status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                artifacts = result.get("artifacts", [])
                if artifacts:
                    b64_data = artifacts[0].get("base64")
                    img_bytes = base64.b64decode(b64_data)
                    saved_url = save_generated_image_bytes(img_bytes, prefix="sdxl")
                    print(f"✅ Stability AI image generated & saved: {saved_url}")
                    return {
                        "data": {
                            "generated": [saved_url],
                            "status": "COMPLETED"
                        }
                    }
            
            self._handle_balance_response(response)
            print(f"⚠️ Stability AI returned status {response.status_code}: {response.text[:200]}. Falling back to Pollinations...")
            return await pollinations_api.text_to_image(prompt, style)
        except Exception as e:
            print(f"⚠️ Stability AI text-to-image exception: {e}. Falling back to Pollinations...")
            return await pollinations_api.text_to_image(prompt, style)

    async def image_to_image(self, image_data: bytes, prompt: str, style: str = "realistic", user_type: str = "home") -> dict:
        """Transform existing image using Stability AI SDXL 1.0, falling back to OpenCV/PIL studio filters."""
        if not self._is_available():
            return await pollinations_api.image_to_image(image_data, prompt, style)

        url = f"{self.base_url}/v1/generation/stable-diffusion-xl-1024-v1-0/image-to-image"
        
        try:
            print(f"🎨 Making image-to-image request to Stability AI SDXL...")
            prepped_image_data = prepare_image_for_sdxl(image_data)
            
            style_info = STYLE_PRESETS.get(style, STYLE_PRESETS["realistic"])
            business_tag = ", high production value, crisp branding" if user_type == "business" else ""
            enhanced_prompt = f"{prompt}, {style_info['tag']}{business_tag}"
            
            files = {
                'init_image': ('image.png', prepped_image_data, 'image/png'),
            }
            data = {
                'text_prompts[0][text]': enhanced_prompt,
                'text_prompts[0][weight]': 1.0,
                'text_prompts[1][text]': style_info["negative"],
                'text_prompts[1][weight]': -1.0,
                'cfg_scale': 7,
                'image_strength': 0.35,
                'steps': 25,
                'samples': 1
            }
            
            response = await asyncio.to_thread(
                requests.post, url, headers=self.headers, files=files, data=data, timeout=50
            )
            print(f"📊 Stability AI image-to-image status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                artifacts = result.get("artifacts", [])
                if artifacts:
                    b64_data = artifacts[0].get("base64")
                    img_bytes = base64.b64decode(b64_data)
                    saved_url = save_generated_image_bytes(img_bytes, prefix="sdxl_transform")
                    print(f"✅ Stability AI transformed image generated & saved: {saved_url}")
                    return {
                        "data": {
                            "generated": [saved_url],
                            "status": "COMPLETED"
                        }
                    }
            
            self._handle_balance_response(response)
            print(f"⚠️ Stability AI image-to-image error {response.status_code}: {response.text[:200]}. Falling back...")
            return await pollinations_api.image_to_image(image_data, prompt, style)
        except Exception as e:
            print(f"⚠️ Stability AI image-to-image exception ({e}). Falling back...")
            return await pollinations_api.image_to_image(image_data, prompt, style)

stability_api = StabilityAPI(STABILITY_API_KEY)

class FreepikAPI:
    """Optional Freepik API integration when valid key is provided"""
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "x-freepik-api-key": api_key,
            "Content-Type": "application/json"
        }
    
    async def text_to_image(self, prompt: str, style: str = "realistic"):
        if not self.api_key or self.api_key.startswith("FPSXb733"):
            return await stability_api.text_to_image(prompt, style)
        return await stability_api.text_to_image(prompt, style)
        
    async def image_to_image(self, image_data: bytes, prompt: str, style: str = "realistic"):
        return await stability_api.image_to_image(image_data, prompt, style)

freepik_api = FreepikAPI(FREEPIK_API_KEY)

@app.get("/api/proxy-image")
async def proxy_image(prompt: str = "visual art", style: str = "realistic", seed: int = 42):
    """Server-side proxy that returns valid AI generated image bytes directly."""
    try:
        res_dict = await stability_api.text_to_image(prompt, style)
        gen_url = (res_dict.get("data", {}).get("generated") or [None])[0]
        if gen_url and gen_url.startswith("/static/"):
            local_path = os.path.join(os.path.dirname(__file__), gen_url.lstrip("/"))
            if os.path.exists(local_path):
                with open(local_path, "rb") as f:
                    return Response(content=f.read(), media_type="image/png")
    except Exception as e:
        print(f"⚠️ Proxy image error: {e}")
        raise HTTPException(status_code=503, detail=str(e))

    raise HTTPException(status_code=503, detail="Unable to generate image at the moment")

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Main interface - React SPA if built, else legacy template"""
    react_index = os.path.join(os.path.dirname(__file__), "frontend", "dist", "index.html")
    if os.path.exists(react_index):
        return FileResponse(react_index)
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page"""
    react_index = os.path.join(os.path.dirname(__file__), "frontend", "dist", "index.html")
    if os.path.exists(react_index):
        return FileResponse(react_index)
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Registration page"""
    react_index = os.path.join(os.path.dirname(__file__), "frontend", "dist", "index.html")
    if os.path.exists(react_index):
        return FileResponse(react_index)
    return templates.TemplateResponse("register.html", {"request": request})

# Authentication endpoints
@app.post("/api/register", response_model=Token)
async def register(user: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    try:
        print(f"🔐 Registration attempt for user: {user.username}")
        print(f"🔐 Password length: {len(user.password)} characters, {len(user.password.encode('utf-8'))} bytes")
        
        # Check if user already exists
        db_user = db.query(User).filter(
            (User.username == user.username) | (User.email == user.email)
        ).first()
        
        if db_user:
            raise HTTPException(
                status_code=400,
                detail="Username or email already registered"
            )
        
        # Create new user
        print(f"🔐 Hashing password...")
        hashed_password = get_password_hash(user.password)
        print(f"✅ Password hashed successfully")
        
        db_user = User(
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            user_type=user.user_type,
            hashed_password=hashed_password
        )
        
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        
        # Create access token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": db_user.username}, expires_delta=access_token_expires
        )
        
        print(f"✅ User {user.username} registered successfully")
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": UserResponse.from_orm(db_user)
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Registration error: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")

@app.post("/api/login", response_model=Token)
async def login(user_credentials: UserLogin, db: Session = Depends(get_db)):
    """Login user"""
    try:
        user = authenticate_user(db, user_credentials.username, user_credentials.password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.username}, expires_delta=access_token_expires
        )
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": UserResponse.from_orm(user)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")

@app.get("/api/me", response_model=UserResponse)
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    """Get current user info"""
    return UserResponse.from_orm(current_user)

# Chat session endpoints
@app.post("/api/chat/sessions", response_model=ChatSessionSchema)
async def create_chat_session(
    session_data: ChatSessionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new chat session"""
    try:
        db_session = ChatSession(
            user_id=current_user.id,
            session_name=session_data.session_name or f"Chat {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        )
        
        db.add(db_session)
        db.commit()
        db.refresh(db_session)
        
        return ChatSessionSchema.from_orm(db_session)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create session: {str(e)}")

@app.get("/api/chat/sessions", response_model=List[ChatSessionSchema])
async def get_chat_sessions(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all chat sessions for current user"""
    try:
        sessions = db.query(ChatSession).filter(
            ChatSession.user_id == current_user.id
        ).order_by(ChatSession.updated_at.desc()).all()
        
        return [ChatSessionSchema.from_orm(session) for session in sessions]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get sessions: {str(e)}")

@app.get("/api/chat/sessions/{session_id}", response_model=ChatSessionWithMessages)
async def get_chat_session(
    session_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get a specific chat session with messages"""
    try:
        session = db.query(ChatSession).filter(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
        
        return ChatSessionWithMessages.from_orm(session)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get session: {str(e)}")

@app.post("/api/chat/sessions/{session_id}/messages", response_model=ChatMessageSchema)
async def add_chat_message(
    session_id: int,
    message_data: ChatMessageCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Add a message to a chat session"""
    try:
        # Verify session belongs to user
        session = db.query(ChatSession).filter(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
        
        # Create message
        db_message = ChatMessage(
            session_id=session_id,
            user_id=current_user.id,
            message_type=message_data.message_type,
            content=message_data.content,
            prompt=message_data.prompt,
            style=message_data.style,
            image_url=message_data.image_url,
            generation_type=message_data.generation_type
        )
        
        db.add(db_message)
        db.commit()
        db.refresh(db_message)
        
        # Update session timestamp
        session.updated_at = datetime.now()
        db.commit()
        
        return ChatMessageSchema.from_orm(db_message)
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to add message: {str(e)}")

@app.post("/api/generate/text-to-image")
async def generate_text_to_image(
    prompt: str = Form(...),
    style: str = Form(default="realistic"),
    user_type: str = Form(default="home"),
    session_id: int = Form(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Generate image from text prompt"""
    try:
        # Verify session belongs to user if session_id provided
        session = None
        if session_id:
            session = db.query(ChatSession).filter(
                ChatSession.id == session_id,
                ChatSession.user_id == current_user.id
            ).first()
            
            if not session:
                raise HTTPException(status_code=404, detail="Chat session not found")
        else:
            # Create a new session if none provided
            session = ChatSession(
                user_id=current_user.id,
                session_name=f"Chat {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            )
            db.add(session)
            db.commit()
            db.refresh(session)
        
        # Save user message
        user_message = ChatMessage(
            session_id=session.id,
            user_id=current_user.id,
            message_type="user",
            content=prompt,
            prompt=prompt,
            style=style,
            generation_type="text-to-image"
        )
        db.add(user_message)
        db.commit()
        
        # Generate image using Stability AI SDXL (with automated resilient fallback)
        result = await stability_api.text_to_image(prompt, style, user_type)
        
        # Extract image URL from result
        image_url = None
        if result and result.get("data", {}).get("generated"):
            image_url = result["data"]["generated"][0]
        
        # Save assistant message
        assistant_message = ChatMessage(
            session_id=session.id,
            user_id=current_user.id,
            message_type="assistant",
            content="I've created your visual content!",
            prompt=prompt,
            style=style,
            image_url=image_url,
            generation_type="text-to-image"
        )
        db.add(assistant_message)
        
        # Update session timestamp
        session.updated_at = datetime.now()
        db.commit()
        
        return JSONResponse(content={
            "success": True,
            "data": result,
            "prompt": prompt,
            "style": style,
            "user_type": user_type,
            "session_id": session.id
        })
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )

@app.post("/api/generate/image-to-image")
async def generate_image_to_image(
    file: UploadFile = File(...),
    prompt: str = Form(...),
    style: str = Form(default="realistic"),
    user_type: str = Form(default="home"),
    session_id: int = Form(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Transform existing image based on prompt"""
    try:
        print(f"🖼️ Image-to-image request: {prompt} ({style})")
        
        # Verify session or create a new one
        session = None
        if session_id:
            session = db.query(ChatSession).filter(
                ChatSession.id == session_id,
                ChatSession.user_id == current_user.id
            ).first()
            
        if not session:
            # Create a new session if none provided or not found
            session = ChatSession(
                user_id=current_user.id,
                session_name=f"Chat {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            )
            db.add(session)
            db.commit()
            db.refresh(session)
        
        # Transform image using Stability AI SDXL (with automated resilient fallback)
        image_data = await file.read()
        result = await stability_api.image_to_image(image_data, prompt, style, user_type)
        
        # Extract image URL from result
        image_url = None
        if result and result.get("data", {}).get("generated"):
            image_url = result["data"]["generated"][0]
        elif result and result.get("data", {}).get("images"):
            image_url = result["data"]["images"][0]
        
        # Save messages to database session
        if session:
            try:
                # Save user message
                user_message = ChatMessage(
                    session_id=session.id,
                    user_id=current_user.id,
                    message_type="user",
                    content=f"Transform image: {prompt}",
                    prompt=prompt,
                    style=style,
                    generation_type="image-to-image"
                )
                db.add(user_message)
                
                # Save assistant message
                assistant_message = ChatMessage(
                    session_id=session.id,
                    user_id=current_user.id,
                    message_type="assistant",
                    content="I've transformed your image!",
                    prompt=prompt,
                    style=style,
                    image_url=image_url,
                    generation_type="image-to-image"
                )
                db.add(assistant_message)
                
                # Update session timestamp
                session.updated_at = datetime.now()
                db.commit()
                print(f"✅ Saved to session {session.id}")
            except Exception as e:
                print(f"⚠️ Failed to save to session: {e}")
                db.rollback()
        else:
            print(f"ℹ️ No session - transformation completed without saving to database")
        
        return JSONResponse(content={
            "success": True,
            "data": result,
            "prompt": prompt,
            "style": style,
            "user_type": user_type,
            "session_id": session.id if session else None,
            "original_filename": file.filename
        })
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )

# LLM Service Implementation (Supports OpenRouter API & Gemini API)
class LLMService:
    def __init__(self):
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        self.openrouter_model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.0-flash-001")
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
    
    async def enhance_prompt(self, prompt: str, style: str = "realistic", user_type: str = "home") -> str:
        """Use OpenRouter or Gemini LLM to enrich image prompt"""
        system_instruction = (
            f"You are an expert AI prompt engineer for image generation models like Stable Diffusion and Freepik Mystic. "
            f"Refine and enhance the following user prompt for a '{style}' aesthetic, suited for a '{user_type}' context. "
            f"Make it descriptive, vivid, detailed, specifying lighting, texture, composition, and mood. "
            f"Output ONLY the final enhanced prompt text without any introductory text, quotes, or markdown formatting."
        )

        # Method 1: OpenRouter API
        if self.openrouter_api_key:
            try:
                url = "https://openrouter.ai/api/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {self.openrouter_api_key}",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "Vizzy Chat AI Platform",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": self.openrouter_model,
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": f"User Prompt: {prompt}"}
                    ]
                }
                print(f"🤖 Sending prompt enhancement request to OpenRouter ({self.openrouter_model})...")
                res = requests.post(url, headers=headers, json=payload, timeout=12)
                if res.status_code == 200:
                    data = res.json()
                    enhanced = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                    if enhanced:
                        print(f"✅ OpenRouter prompt enhancement succeeded!")
                        return enhanced
                else:
                    print(f"⚠️ OpenRouter API status {res.status_code}: {res.text}")
            except Exception as e:
                print(f"⚠️ OpenRouter prompt enhancement error: {e}")

        # Method 2: Google Gemini API Direct
        if self.gemini_api_key:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
                payload = {
                    "contents": [{
                        "parts": [{"text": f"{system_instruction}\n\nUser Prompt: {prompt}"}]
                    }]
                }
                res = requests.post(url, json=payload, timeout=10)
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            enhanced = parts[0].get("text", "").strip()
                            if enhanced:
                                return enhanced
            except Exception as e:
                print(f"⚠️ Gemini API prompt enhancement error: {e}")
        
        # Method 3: Built-in intelligent prompt enhancement fallback
        style_enhancements = {
            "realistic": "hyper-realistic, 8k resolution, cinematic lighting, ultra-detailed texture, photorealistic depth of field, 35mm lens shot",
            "artistic": "painterly masterpiece, expressive brushstrokes, dramatic volumetric lighting, rich color palette, oil on canvas texture",
            "cartoon": "vibrant animated concept art, clean line work, expressive character design, cheerful color tones, Disney/Pixar 3D style",
            "abstract": "geometric abstract composition, vivid color gradients, surreal light rays, high contrast, modern digital art",
            "vintage": "retro 1970s aesthetic, muted warm film grain, classic nostalgia, soft vintage bloom, polaroid color balance",
            "portrait": "editorial portrait photograph, studio lighting setup, sharp focus on details, elegant mood, professional photography"
        }
        
        business_tags = "professional commercial quality, sleek brand aesthetic, high-end production value" if user_type == "business" else "evocative atmosphere, artistic vision, emotional resonance"
        style_tag = style_enhancements.get(style, "high quality visual, 8k render")
        
        return f"{prompt}, {style_tag}, {business_tags}"
        
    async def chat_assistant(self, user_message: str, style: str = "realistic", user_type: str = "home") -> str:
        """Converse as a visual creation AI assistant via OpenRouter or Gemini"""
        system_prompt = (
            f"You are Vizzy AI, a friendly creative visual assistant helping a user ({user_type} mode) generate and transform artwork. "
            f"Give helpful creative advice, visual ideas, style recommendations, or answer their question in a concise, encouraging tone. Keep answers under 3 paragraphs."
        )

        # Method 1: OpenRouter API
        if self.openrouter_api_key:
            try:
                url = "https://openrouter.ai/api/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {self.openrouter_api_key}",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "Vizzy Chat AI Platform",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": self.openrouter_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_message}
                    ]
                }
                print(f"🤖 Sending chat request to OpenRouter ({self.openrouter_model})...")
                res = requests.post(url, headers=headers, json=payload, timeout=12)
                if res.status_code == 200:
                    data = res.json()
                    reply = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                    if reply:
                        print(f"✅ OpenRouter chat succeeded!")
                        return reply
                else:
                    print(f"⚠️ OpenRouter API chat status {res.status_code}: {res.text}")
            except Exception as e:
                print(f"⚠️ OpenRouter chat error: {e}")

        # Method 2: Google Gemini API Direct
        if self.gemini_api_key:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
                payload = {
                    "contents": [{
                        "parts": [{"text": f"{system_prompt}\n\nUser: {user_message}"}]
                    }]
                }
                res = requests.post(url, json=payload, timeout=10)
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            reply = parts[0].get("text", "").strip()
                            if reply:
                                return reply
            except Exception as e:
                print(f"⚠️ Gemini API chat error: {e}")
        
        # Method 3: Fallback response engine
        msg_lower = user_message.lower()
        if "help" in msg_lower or "how" in msg_lower or "what" in msg_lower:
            return "I am Vizzy AI, your creative visual co-pilot! You can describe any visual concept, pick an artistic style (Realistic, Artistic, Cartoon, Abstract, Vintage, Portrait), or upload a photo to transform. Tap the ✨ Magic AI button to let LLM refine your prompts into high-definition masterpieces!"
        elif user_type == "business":
            return f"I've analyzed your creative brief: '{user_message}'. Formatted with {style} styling for maximum brand impact. Ready to generate commercial-grade visual assets!"
        else:
            return f"Love this concept: '{user_message}' with {style} aesthetics! Ready to bring this visual imagination to life."

llm_service = LLMService()

# LLM Endpoints
@app.post("/api/llm/enhance-prompt")
async def enhance_prompt_endpoint(req: LLMEnhanceRequest):
    """Enhance user prompt using LLM"""
    try:
        enhanced = await llm_service.enhance_prompt(req.prompt, req.style, req.user_type)
        return {"success": True, "original_prompt": req.prompt, "enhanced_prompt": enhanced}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/llm/chat")
async def llm_chat_endpoint(req: LLMChatRequest):
    """Chat with LLM AI Visual Assistant"""
    try:
        reply = await llm_service.chat_assistant(req.message, req.style, req.user_type)
        return {"success": True, "message": reply}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    llm_provider = "openrouter" if os.getenv("OPENROUTER_API_KEY") else ("gemini" if os.getenv("GEMINI_API_KEY") else "fallback_engine")
    return {
        "status": "healthy", 
        "service": "Vizzy Chat AI Platform", 
        "database_connected": DATABASE_CONNECTED,
        "llm_provider": llm_provider,
        "openrouter_model": os.getenv("OPENROUTER_MODEL", "google/gemini-2.0-flash-001") if os.getenv("OPENROUTER_API_KEY") else None
    }

# SPA Static Asset & Fallback Routing for React Frontend
frontend_dist = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="react-assets")
    
    @app.get("/{full_path:path}")
    async def serve_react_app(request: Request, full_path: str):
        # Ignore API and Static paths
        if full_path.startswith("api/") or full_path.startswith("static/"):
            raise HTTPException(status_code=404, detail="Not Found")
        
        target_file = os.path.join(frontend_dist, full_path)
        if os.path.exists(target_file) and os.path.isfile(target_file):
            return FileResponse(target_file)
        return FileResponse(os.path.join(frontend_dist, "index.html"))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)