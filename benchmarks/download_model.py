from pathlib import Path
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parents[1]

MODEL_DIR = ROOT / "models" / "pretrained"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

REPO_ID = "Qwen/Qwen3-1.7B-GGUF"
FILENAME = "Qwen3-1.7B-Q8_0.gguf"

print("=" * 60)
print("TWIGGY GENIE - MODEL DOWNLOAD")
print("=" * 60)

print("Downloading:", FILENAME)
print("Please wait...")

model_path = hf_hub_download(
    repo_id=REPO_ID,
    filename=FILENAME,
    local_dir=str(MODEL_DIR)
)

size_gb = Path(model_path).stat().st_size / (1024 ** 3)

print("\nDownload successful!")
print("Model location:", model_path)
print(f"Model size: {size_gb:.2f} GiB")