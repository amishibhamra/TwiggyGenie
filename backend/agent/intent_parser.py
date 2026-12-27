import json
import time

from pydantic import ValidationError

from backend.agent.local_model import (
    get_local_model
)

from backend.agent.schemas import FoodIntent

from backend.agent.prompts import (
    INTENT_SYSTEM_PROMPT
)

from backend.agent.constraint_extractor import (
    reconcile_intent
)


class IntentParser:

    def __init__(self):

        self.model = get_local_model()

    def parse(self, message: str) -> dict:

        message = message.strip()

        if not message:
            raise ValueError(
                "Customer message cannot be empty."
            )

        if len(message) > 1000:
            raise ValueError(
                "Customer message is too long."
            )

        start = time.perf_counter()

        result = {}

        messages = [
            {
                "role": "system",
                "content": INTENT_SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": message + "\n/no_think"
            }
        ]

        try:

            result = self.model.generate(
                messages=messages,
                json_mode=True,
                json_schema=(
                    FoodIntent.model_json_schema()
                ),
                temperature=0.0,
                max_tokens=384
            )

            if result["finish_reason"] == "length":
                raise ValueError(
                    "Incomplete model output."
                )

            raw_data = json.loads(
                result["content"]
            )

            if not isinstance(raw_data, dict):
                raise ValueError(
                    "Expected a JSON object."
                )

            # Merge model understanding with
            # deterministic constraint extraction.
            corrected_data = reconcile_intent(
                message,
                raw_data
            )

            validated = FoodIntent.model_validate(
                corrected_data
            )

            elapsed = time.perf_counter() - start

            return {
                "success": True,
                "intent": validated.model_dump(),
                "metrics": {
                    "latency_seconds":
                        round(elapsed, 3),
                    "prompt_tokens":
                        result.get("prompt_tokens", 0),
                    "completion_tokens":
                        result.get(
                            "completion_tokens", 0
                        ),
                    "external_api_calls": 0
                }
            }

        except (
            json.JSONDecodeError,
            ValidationError,
            ValueError,
            TypeError,
            RuntimeError
        ):

            elapsed = time.perf_counter() - start

            return {
                "success": False,
                "intent": FoodIntent(
                    intent="clarify",
                    clarification_question=(
                        "Could you clarify what food "
                        "or order action you want?"
                    )
                ).model_dump(),
                "metrics": {
                    "latency_seconds":
                        round(elapsed, 3),
                    "external_api_calls": 0
                },
                "error": "Invalid structured intent"
            }