import requests
import torch
import numpy as np
from PIL import Image
import io
import base64

def base64_to_tensor(b64_str):
    img_data = base64.b64decode(b64_str)
    img = Image.open(io.BytesIO(img_data)).convert("RGB")
    return torch.from_numpy(np.array(img).astype(np.float32) / 255.0).unsqueeze(0)

class GLM_SGLang_API_Node:
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "api_url": ("STRING", {"default": "http://127.0.0.1:30000/v1/images/generations"}), 
                "prompt": ("STRING", {"multiline": True, "default": "A cyberpunk city"}),
                # === 新增参数 ===
                "seed": ("INT", {"default": -1, "min": -1, "max": 0xffffffffffffffff}),
                "steps": ("INT", {"default": 50, "min": 1, "max": 200, "step": 1}),
                "guidance_scale": ("FLOAT", {"default": 1.5, "min": 1.0, "max": 20.0, "step": 0.1}),
                # ===============
                "width": ("INT", {"default": 1024, "min": 512, "max": 8192, "step": 32}),
                "height": ("INT", {"default": 1024, "min": 512, "max": 8192, "step": 32}),
            },
            "optional": {
                "image": ("IMAGE",),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "generate_api"
    CATEGORY = "GLM-Image"

    def generate_api(self, api_url, prompt, seed, steps, guidance_scale, width, height, image=None):
        TIMEOUT_SECONDS = 600

        # ================= I2I Mode =================
        if image is not None:
            if "generations" in api_url:
                url = api_url.replace("generations", "edits")
            else:
                url = api_url

            files = []
            batch_size = image.shape[0]
            print(f"GLM Plugin: I2I Batch={batch_size}, Steps={steps}, Seed={seed}")

            for i in range(batch_size):
                slice_img = image[i]
                pil_img = Image.fromarray(np.clip(255. * slice_img.cpu().numpy(), 0, 255).astype(np.uint8))
                img_byte_arr = io.BytesIO()
                pil_img.save(img_byte_arr, format='PNG')
                files.append(('image', (f'input_{i}.png', img_byte_arr.getvalue(), 'image/png')))

            data = {
                'model': 'zai-org/GLM-Image',
                'prompt': prompt,
                'n': 1,
                'response_format': 'b64_json',
                'size': f"{width}x{height}",
                'guidance_scale': str(guidance_scale),
                'num_inference_steps': str(steps),
                'seed': str(seed)
            }
            
            try:
                response = requests.post(url, files=files, data=data, timeout=TIMEOUT_SECONDS)
            except Exception as e:
                print(f"Connection Error: {e}")
                return (torch.zeros((1, 512, 512, 3)),)

        # ================= T2I Mode =================
        else:
            print(f"GLM Plugin: T2I Steps={steps}, Seed={seed}")
            headers = {"Content-Type": "application/json"}
            payload = {
                "model": "zai-org/GLM-Image",
                "prompt": prompt,
                "n": 1,
                "response_format": "b64_json",
                "size": f"{width}x{height}",
                "guidance_scale": guidance_scale,
                "num_inference_steps": steps,
                "seed": seed
            }
            try:
                response = requests.post(api_url, headers=headers, json=payload, timeout=TIMEOUT_SECONDS)
            except Exception as e:
                print(f"Connection Error: {e}")
                return (torch.zeros((1, 512, 512, 3)),)

        if response.status_code == 200:
            try:
                resp_json = response.json()
                if not resp_json.get('data'):
                    return (torch.zeros((1, 512, 512, 3)),)
                b64_json = resp_json['data'][0]['b64_json']
                return (base64_to_tensor(b64_json),)
            except Exception as e:
                return (torch.zeros((1, 512, 512, 3)),)
        else:
            print(f"API Error {response.status_code}: {response.text}")
            return (torch.zeros((1, 512, 512, 3)),)

NODE_CLASS_MAPPINGS = { "GLM_SGLang_API": GLM_SGLang_API_Node }
NODE_DISPLAY_NAME_MAPPINGS = { "GLM_SGLang_API": "GLM-Image (SGLang API)" }
