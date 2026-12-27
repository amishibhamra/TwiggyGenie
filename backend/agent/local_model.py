import re
import time
import threading

from functools import lru_cache
from llama_cpp import Llama

from backend.agent.config import (
    MODEL_PATH,
    MODEL_CONTEXT_SIZE,
    MODEL_THREADS,
    MODEL_GPU_LAYERS,
    MODEL_TEMPERATURE,
    MODEL_MAX_TOKENS,
    MODEL_SEED
)


class LocalModel:

    def __init__(self):

        if not MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"Model not found: {MODEL_PATH}"
            )

        self.lock = threading.Lock()

        print("Loading Twiggy Genie local model...")

        start = time.perf_counter()

        self.model = Llama(
            model_path=str(MODEL_PATH),
            n_ctx=MODEL_CONTEXT_SIZE,
            n_threads=MODEL_THREADS,
            n_gpu_layers=MODEL_GPU_LAYERS,
            seed=MODEL_SEED,
            verbose=False
        )

        self.load_time = (
            time.perf_counter() - start
        )

        print(
            f"Model loaded in "
            f"{self.load_time:.2f} seconds."
        )

    def generate(
        self,
        messages: list[dict],
        max_tokens: int = MODEL_MAX_TOKENS,
        temperature: float = MODEL_TEMPERATURE,
        json_mode: bool = False,
        json_schema: dict | None = None
    ) -> dict:

        if not messages:
            raise ValueError(
                "Messages cannot be empty."
            )

        parameters = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }

        if json_mode or json_schema is not None:

            parameters["response_format"] = {
                "type": "json_object"
            }

            if json_schema is not None:

                parameters["response_format"]["schema"] = (
                    json_schema
                )

        with self.lock:

            start = time.perf_counter()

            response = self.model.create_chat_completion(
                **parameters
            )

            elapsed = (
                time.perf_counter() - start
            )

        content = response["choices"][0]["message"]["content"]

        content = re.sub(
            r"<think>.*?</think>",
            "",
            content or "",
            flags=re.DOTALL
        ).strip()

        if "<think>" in content:
            content = content.split("<think>", 1)[0].strip()

        usage = response.get("usage", {})

        completion_tokens = usage.get(
            "completion_tokens", 0
        )

        return {
            "content": content,
            "latency_seconds": round(elapsed, 3),
            "prompt_tokens": usage.get(
                "prompt_tokens", 0
            ),
            "completion_tokens": completion_tokens,
            "total_tokens": usage.get(
                "total_tokens", 0
            ),
            "tokens_per_second": round(
                completion_tokens / elapsed, 2
            ) if elapsed > 0 else 0,
            "external_api_calls": 0,
            "finish_reason": response[
                "choices"
            ][0].get("finish_reason")
        }

    def get_model_info(self) -> dict:

        return {
            "model": MODEL_PATH.name,
            "context_size": MODEL_CONTEXT_SIZE,
            "threads": MODEL_THREADS,
            "gpu_layers": MODEL_GPU_LAYERS,
            "load_time_seconds": round(
                self.load_time, 3
            ),
            "inference": "local",
            "external_api_calls": 0
        }


@lru_cache(maxsize=1)
def get_local_model() -> LocalModel:

    return LocalModel()
