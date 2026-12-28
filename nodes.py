import base64
import io
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from PIL import Image


MODEL_PRESETS = {
    "Gemini Neon (High)": "gemini-4-neon-high",
    "Gemini Helium (High)": "gemini-helium-high",
    "Gemini Carbon (High)": "gemini-4-carbon-high",
    "Gemini Hydrogen (High)": "gemini-4-hydrogen-high",
}


class AntigravityPrompt:
    CATEGORY = "text"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("prompt",)
    FUNCTION = "rewrite"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"forceInput": True}),
                "reference_image": ("IMAGE",),
            },
            "optional": {
                "bridge_token": ("STRING", {"default": "", "multiline": False}),
                "model": (["default", *MODEL_PRESETS, "flash_lite", "flash", "pro"],),
                "model_id": ("STRING", {"default": "", "multiline": False}),
            },
        }

    def rewrite(self, text, reference_image, bridge_token="", model="default", model_id=""):
        if not text.strip():
            raise ValueError("Connect a text input containing instructions for Antigravity.")
        if reference_image.shape[0] != 1:
            raise ValueError("Antigravity Prompt accepts one reference image per request.")

        token = bridge_token.strip() or os.environ.get(
            "ANTIGRAVITY_BRIDGE_TOKEN", os.environ.get("CODEX_BRIDGE_TOKEN", "")
        ).strip()
        if not token:
            raise RuntimeError("Enter bridge_token or set ANTIGRAVITY_BRIDGE_TOKEN before starting ComfyUI.")

        pixels = (reference_image[0].detach().cpu().clamp(0, 1) * 255).byte().numpy()
        image = Image.fromarray(pixels).convert("RGB")
        image.thumbnail((1536, 1536), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        payload = {
            "instruction": text,
            "image_png": base64.b64encode(buffer.getvalue()).decode("ascii"),
        }
        selected_model = model_id.strip() or MODEL_PRESETS.get(model, model)
        if selected_model != "default":
            payload["model"] = selected_model

        port = int(os.environ.get(
            "ANTIGRAVITY_BRIDGE_REMOTE_PORT", os.environ.get("CODEX_BRIDGE_REMOTE_PORT", "18787")
        ))
        request = Request(
            f"http://127.0.0.1:{port}/rewrite",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with build_opener(ProxyHandler({})).open(request, timeout=135) as response:
                result = json.load(response)
        except HTTPError as exc:
            detail = exc.reason
            try:
                detail = json.load(exc).get("error", detail)
            except (ValueError, AttributeError):
                pass
            raise RuntimeError(f"Antigravity bridge HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise RuntimeError(
                f"Cannot reach the Antigravity bridge on 127.0.0.1:{port}. "
                "Check the SSH tunnel and the bridge on your computer."
            ) from exc
        except ValueError as exc:
            raise RuntimeError("Antigravity bridge returned invalid JSON.") from exc

        text = result.get("text") if isinstance(result, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("Antigravity bridge returned no prompt text.")
        return (text,)
