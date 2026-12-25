import asyncio
import time

from backend.agent.intent_parser import (
    IntentParser
)

from backend.agent.tool_router import (
    ToolRouter
)

from backend.agent.mcp_client import (
    AgentMCPClient
)

from backend.agent.conversation import (
    ConversationState
)

from backend.agent.guardrails import (
    AgentGuardrails
)

from backend.agent.response_builder import (
    ResponseBuilder
)


class GenieAgent:

    def __init__(
        self,
        token: str,
        profile_diet: str,
        profile_allergens: list[str],
        profile_budget: int
    ):

        self.parser = IntentParser()

        self.router = ToolRouter()

        self.mcp = AgentMCPClient(token)

        self.guardrails = AgentGuardrails()

        self.response_builder = ResponseBuilder()

        self.state = ConversationState(
            profile_diet=profile_diet,
            profile_allergens=profile_allergens,
            profile_budget=profile_budget
        )

        self.lock = asyncio.Lock()

    async def chat(
        self,
        message: str
    ) -> dict:

        async with self.lock:

            return await self.process_message(
                message
            )

    async def process_message(
        self,
        message: str
    ) -> dict:

        start = time.perf_counter()

        trace = []

        self.state.add_message(
            "user", message
        )

        try:

            parsed = await asyncio.to_thread(
                self.parser.parse,
                message
            )

            intent = parsed["intent"]

            trace.append({
                "stage": "intent_extraction",
                "intent": intent,
                "metrics": parsed["metrics"]
            })

            if not parsed["success"]:

                return self.finish(
                    "Could you clarify your request?",
                    trace,
                    start
                )

            self.state.merge_constraints(
                intent
            )

            if intent["intent"] == "recommend_food":

                intent = {
                    **intent,
                    **self.state.active_constraints
                }

            elif intent["intent"] in (
                "search_restaurants",
                "get_menu"
            ):

                active = (
                    self.state.active_constraints
                )

                if (
                    active["diet"]
                        != self.state.profile_diet
                    or set(active["allergens"])
                        - set(
                            self.state.profile_allergens
                        )
                    or active["spice"] is not None
                    or active["max_delivery_minutes"]
                        is not None
                ):

                    return self.finish(
                        "Your current preferences "
                        "require a filtered food "
                        "search. Would you like "
                        "matching dish recommendations?",
                        trace,
                        start
                    )

                intent["budget"] = active["budget"]

            route = self.router.route(
                intent,
                self.state.get_routing_context()
            )

            trace.append({
                "stage": "tool_routing",
                "decision": route
            })

            if route["action"] != "tool_call":

                return self.finish(
                    route.get("message")
                    or "Could you clarify your request?",
                    trace,
                    start
                )

            decision = (
                self.guardrails.validate_route(
                    route
                )
            )

            trace.append({
                "stage": "guardrails",
                "decision": decision
            })

            if not decision["allowed"]:

                return self.finish(
                    decision["reason"],
                    trace,
                    start
                )

            tool = route["tool"]

            result = await self.mcp.call_tool(
                tool,
                route["arguments"]
            )

            data = result["data"]

            if tool == "recommend_food":

                safe_dishes = (
                    self.guardrails
                    .validate_recommendations(
                        data.get(
                            "recommendations", []
                        ),
                        self.state.active_constraints
                    )
                )

                data = {
                    **data,
                    "recommendations": safe_dishes,
                    "returned_dishes": len(safe_dishes)
                }

            trace.append({
                "stage": "mcp_execution",
                "tool": tool,
                "arguments": route["arguments"],
                "success": result["success"],
                "latency_seconds":
                    result["latency_seconds"]
            })

            self.state.update_from_tool(
                tool,
                data
            )

            response = (
                self.response_builder.build(
                    tool,
                    data
                )
            )

            return self.finish(
                response,
                trace,
                start,
                data
            )

        except Exception as error:

            trace.append({
                "stage": "error",
                "error_type": type(error).__name__
            })

            return self.finish(
                "I could not complete that request. "
                "Please try again.",
                trace,
                start,
                success=False
            )

    def finish(
        self,
        response: str,
        trace: list,
        start: float,
        data=None,
        success: bool = True
    ) -> dict:

        self.state.add_message(
            "assistant", response
        )

        return {
            "success": success,
            "response": response,
            "data": data,
            "tool_trace": trace,
            "latency_seconds": round(
                time.perf_counter() - start,
                3
            ),
            "external_llm_api_calls": 0
        }