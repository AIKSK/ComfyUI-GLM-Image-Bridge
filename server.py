import uvicorn
from fastapi import FastAPI, Request, File, UploadFile, Form
from diffusers.pipelines.glm_image import GlmImagePipeline
import torch
import base64
import io
from PIL import Image
from typing import List
import random

app = FastAPI()

print("==================================================")
print("正在加载 GLM-Image (全参数版: Steps/Seed/CFG)...")
print("==================================================")

try:
    pipe = GlmImagePipeline.from_pretrained(
        ".", 
        torch_dtype=torch.bfloat16,
        device_map="cuda"
    )
    print(">>> 模型加载成功！")
except Exception as e:
    import traceback
    traceback.print_exc()
    raise e

def image_to_base64(img):
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode("utf-8")

def align_to_32(x):
    return (int(x) // 32) * 32

def get_generator(seed):
    if seed is None or seed < 0:
        seed = random.randint(0, 2**32 - 1)
    print(f"   -> Using Seed: {seed}")
    return torch.Generator(device="cuda").manual_seed(seed)

# 1. 文生图 (T2I)
@app.post("/v1/images/generations")
async def generate_image(request: Request):
    try:
        data = await request.json()
        prompt = data.get("prompt", "")
        # 获取参数
        cfg = float(data.get("guidance_scale", 1.5))
        steps = int(data.get("num_inference_steps", 50))
        seed = int(data.get("seed", -1))
        
        size_str = data.get("size", "1024x1024")
        try:
            raw_w, raw_h = map(int, size_str.split("x"))
            w = align_to_32(raw_w)
            h = align_to_32(raw_h)
        except:
            w, h = 1024, 1024
            
        print(f"[T2I] Prompt: {prompt[:20]}... | Steps: {steps} | CFG: {cfg} | Size: {w}x{h}")
        
        with torch.no_grad():
            image = pipe(
                prompt=prompt,
                height=h,
                width=w,
                num_inference_steps=steps, # 动态步数
                guidance_scale=cfg,
                generator=get_generator(seed) # 动态种子
            ).images[0]
            
        return {"data": [{"b64_json": image_to_base64(image)}]}
    except Exception as e:
        print(f"Error: {e}")
        return {"data": []}

# 2. 图生图 (I2I)
@app.post("/v1/images/edits")
async def edit_image(
    prompt: str = Form(...),
    image: List[UploadFile] = File(...),
    size: str = Form("1024x1024"),
    guidance_scale: float = Form(1.5),
    num_inference_steps: int = Form(50), # 接收步数
    seed: int = Form(-1),                # 接收种子
):
    try:
        try:
            raw_w, raw_h = map(int, size.split("x"))
            w = align_to_32(raw_w)
            h = align_to_32(raw_h)
        except:
            w, h = 1024, 1024

        print(f"[I2I] Prompt: {prompt[:20]}... | Steps: {num_inference_steps} | CFG: {guidance_scale} | Size: {w}x{h}")
        
        pil_images = []
        for img_file in image:
            contents = await img_file.read()
            pil_images.append(Image.open(io.BytesIO(contents)).convert("RGB"))

        with torch.no_grad():
            output = pipe(
                prompt=prompt,
                image=pil_images, 
                height=h,
                width=w,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
                generator=get_generator(seed)
            ).images[0]

        return {"data": [{"b64_json": image_to_base64(output)}]}
    except Exception as e:
        print(f"Error: {e}")
        return {"data": []}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=30000)
