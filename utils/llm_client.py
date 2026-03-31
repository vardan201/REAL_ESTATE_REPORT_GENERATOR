# utils/llm_client.py
# Single shared LLM client — import this everywhere instead of creating InferenceClient directly

from huggingface_hub import InferenceClient
from config import config


def get_client() -> InferenceClient:
    """Returns an InferenceClient routed to the correct provider (e.g. novita)."""
    return InferenceClient(
        provider=config.LLM_PROVIDER,   # ← this is the key fix
        api_key=config.HF_TOKEN,
    )