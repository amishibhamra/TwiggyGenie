from pathlib import Path
from llama_cpp import Llama
import time
import psutil
import os

ROOT = Path(__file__).resolve().parents[1]

MODEL_DIR = ROOT / "models" / "pretrained"

models = list(MODEL_DIR.rglob("*.gguf"))

if len(models) != 1:
    raise RuntimeError(
        f"Expected one model file, found {len(models)}"
    )

MODEL_PATH = models[0]

process = psutil.Process(os.getpid())

print("=" * 60)
print("TWIGGY GENIE - LOCAL AI ENGINE")
print("=" * 60)

print("Model:", MODEL_PATH.name)
print("Loading model into memory...")

start = time.perf_counter()

llm = Llama(
    model_path=str(MODEL_PATH),
    n_ctx=2048,
    n_threads=8,
    n_gpu_layers=0,
    verbose=False
)

load_time = time.perf_counter() - start

print(f"Model loading time: {load_time:.2f} seconds")

print(
    f"Process RAM: "
    f"{process.memory_info().rss / (1024 ** 3):.2f} GB"
)

prompt = """
You are Twiggy Genie, a food ordering assistant.

A customer wants vegetarian Indian food under 300 rupees.

Suggest three possible dishes.
Keep your response short.
Do not claim that these dishes are currently available.

/no_think
"""

print("\nGenerating response locally...")

start = time.perf_counter()

response = llm.create_chat_completion(
    messages=[
        {
            "role": "user",
            "content": prompt
        }
    ],
    max_tokens=256,
    temperature=0.2
)

elapsed = time.perf_counter() - start

answer = response["choices"][0]["message"]["content"]

tokens = response.get("usage", {}).get(
    "completion_tokens", 0
)

print("\nAI RESPONSE:")
print(answer)

print("\nPERFORMANCE METRICS")
print("-" * 40)

print(f"Response time: {elapsed:.2f} seconds")
print(f"Generated tokens: {tokens}")

print(
    f"Effective tokens per second: "
    f"{tokens / elapsed:.2f}"
)

print(
    f"Process RAM: "
    f"{process.memory_info().rss / (1024 ** 3):.2f} GB"
)

print("\nInference completed locally.")
print("External LLM API calls: 0")