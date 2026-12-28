from .nodes import CodexPrompt

NODE_CLASS_MAPPINGS = {"LocalCodexPrompt": CodexPrompt}
NODE_DISPLAY_NAME_MAPPINGS = {"LocalCodexPrompt": "Codex Prompt (Local Bridge)"}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
