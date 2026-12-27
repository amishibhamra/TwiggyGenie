import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = Path(
    os.getenv(
        "TWIGGY_MODEL_PATH",
        str(
            ROOT_DIR
            / "models"
            / "pretrained"
            / "Qwen3-1.7B-Q8_0.gguf"
        )
    )
)

MODEL_CONTEXT_SIZE = 2048
MODEL_THREADS = 8
MODEL_GPU_LAYERS = 0

MODEL_TEMPERATURE = 0.1
MODEL_MAX_TOKENS = 256
MODEL_SEED = 42

COMMERCE_URL = os.getenv(
    "COMMERCE_BASE_URL",
    "http://127.0.0.1:8080"
)

MCP_URL = os.getenv(
    "TWIGGY_MCP_URL",
    "http://127.0.0.1:8081/mcp"
)

AGENT_MAX_TOOL_CALLS = 8
AGENT_MAX_HISTORY = 10