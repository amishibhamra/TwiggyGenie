
import asyncio
import re
import time

from backend.agent.intent_parser import IntentParser
from backend.agent.tool_router import ToolRouter
from backend.agent.mcp_client import AgentMCPClient
from backend.agent.conversation import ConversationState
from backend.agent.guardrails import AgentGuardrails
from backend.agent.response_builder import ResponseBuilder


class SafeStop(Exception):
    pass


class GenieAgent:

    NUMBERS = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "first": 1,
        "second": 2,
        "third": 3,
        "fourth": 4,
        "fifth": 5
    }

    APPROVALS = {
        "yes",
        "confirm",
        "yes confirm",
        "confirm order",
        "confirm the order",
        "yes confirm the order",
        "yes place the order",
        "confirm expensive order"
    }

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
        self.trace = []
        self.extra_approval = False

    @property
    def constraints(self):
        return self.state.active_constraints

    async def call(self, tool, arguments=None):

        arguments = arguments or {}

        result = await self.mcp.call_tool(
            tool, arguments
        )

        self.trace.append({
            "stage": "mcp_execution",
            "tool": tool,
            "arguments": {
                k: v for k, v in arguments.items()
                if k != "confirmation_id"
            },
            "success": result["success"],
            "latency_seconds": result.get(
                "latency_seconds", 0
            )
        })

        if not result["success"]:
            raise SafeStop(
                "The requested operation could not be completed."
            )

        return result["data"]

    def finish(
        self,
        response,
        start,
        data=None,
        success=True
    ):

        self.state.add_message(
            "assistant", response
        )

        return {
            "success": success,
            "response": response,
            "data": data,
            "tool_trace": list(self.trace),
            "latency_seconds": round(
                time.perf_counter() - start, 3
            ),
            "external_llm_api_calls": 0
        }

    def number_value(self, value):

        if value.isdigit():
            return int(value)

        return self.NUMBERS.get(value)

    # Select dishes from previous recommendations.

    def find_recommendation(self, message):

        dishes = self.state.recommendations

        if not dishes:
            raise SafeStop(
                "Let me recommend some dishes first."
            )

        match = re.search(
            r"\b(?:option|number|dish)\s+(\d+)\b",
            message
        )

        index = None

        if match:

            index = int(match.group(1))

        else:

            match = re.search(
                r"\b(first|second|third|fourth|fifth)\b",
                message
            )

            if match:
                index = self.number_value(
                    match.group(1)
                )

        if index is not None:

            if not 1 <= index <= len(dishes):

                raise SafeStop(
                    "Please choose a valid option number."
                )

            return self.state.select_dish(index)

        matching = [
            dish for dish in dishes
            if dish["dish_name"].lower() in message
        ]

        if len(matching) == 1:
            return matching[0]

        if len(dishes) == 1:
            return dishes[0]

        raise SafeStop(
            "Which dish would you like? "
            "Please choose an option number."
        )

    def choose_cart_item(self, cart, message):

        items = cart.get("items", [])

        if not items:

            raise SafeStop(
                "Your cart is empty. "
                "Which dish would you like to add?"
            )

        matching = [
            item for item in items
            if item["dish_name"].lower() in message
        ]

        if len(matching) == 1:
            return matching[0]

        if len(items) == 1:
            return items[0]

        raise SafeStop(
            "Which cart item would you like to change?"
        )

    # Food recommendation using the MCP server.

    async def recommend(self, intent):

        restaurant_id = None

        restaurant_name = intent.get(
            "restaurant_name"
        )

        if restaurant_name:

            restaurants = await self.call(
                "search_restaurants",
                {
                    "name": restaurant_name,
                    "limit": 20
                }
            )

            if isinstance(restaurants, dict):

                restaurants = (
                    restaurants.get("result")
                    or restaurants.get("restaurants")
                    or restaurants.get("items")
                    or []
                )

            if not isinstance(restaurants, list):
                raise SafeStop(
                    "I could not identify that restaurant."
                )

            matches = [
                restaurant
                for restaurant in restaurants
                if isinstance(restaurant, dict)
                and str(
                    restaurant.get("name")
                    or restaurant.get("restaurant_name")
                    or ""
                ).strip().casefold()
                == restaurant_name.strip().casefold()
            ]

            if len(matches) != 1:

                raise SafeStop(
                    f"I could not find exactly one available "
                    f"restaurant named {restaurant_name}. "
                    "Would you like to choose another restaurant?"
                )

            restaurant_id = (
                matches[0].get("id")
                or matches[0].get("restaurant_id")
            )

            if not restaurant_id:

                raise SafeStop(
                    "The restaurant could not be identified."
                )

        arguments = {
            "restaurant_id": restaurant_id,
            "budget": self.constraints["budget"],
            "allergens": self.constraints["allergens"],
            "spice": self.constraints["spice"],
            "cuisine": intent.get("cuisine"),
            "dish_name": intent.get("dish_name"),
            "quantity": intent.get("quantity") or 1,
            "max_delivery_minutes":
                self.constraints["max_delivery_minutes"],
            "strict_spice":
                self.constraints["spice"] is not None,
            "limit": 50
        }

        arguments = {
            k: v for k, v in arguments.items()
            if v is not None
        }

        data = await self.call(
            "recommend_food",
            arguments
        )

        safe = (
            self.guardrails.validate_recommendations(
                data.get("recommendations", []),
                self.constraints
            )
        )[:5]

        data["recommendations"] = safe
        data["returned_dishes"] = len(safe)

        self.state.update_from_tool(
            "recommend_food", data
        )

        return data

    # Revalidate all cart items before mutations
    # and before order confirmation.

    async def validate_items(self, items):

        total = 0

        for item in items:

            quantity = int(item["quantity"])

            if not 1 <= quantity <= 100:

                raise SafeStop("Invalid quantity.")

            arguments = {
                "restaurant_id": item["restaurant_id"],
                "dish_name": item["dish_name"],
                "quantity": quantity,
                "budget": self.constraints["budget"],
                "allergens": self.constraints["allergens"],
                "spice": self.constraints["spice"],
                "max_delivery_minutes":
                    self.constraints["max_delivery_minutes"],
                "strict_spice":
                    self.constraints["spice"] is not None,
                "limit": 50
            }

            arguments = {
                k: v for k, v in arguments.items()
                if v is not None
            }

            data = await self.call(
                "recommend_food", arguments
            )

            matching = [
                dish
                for dish in data.get(
                    "recommendations", []
                )
                if dish["dish_id"] == item["dish_id"]
            ]

            safe = (
                self.guardrails.validate_recommendations(
                    matching,
                    self.constraints
                )
            )

            if not safe:

                raise SafeStop(
                    f"{item['dish_name']} no longer meets "
                    "your requirements or availability."
                )

            total += safe[0]["total_price"]

        if total > self.constraints["budget"]:

            raise SafeStop(
                f"The cart costs Rs {total}, above your "
                f"Rs {self.constraints['budget']} budget."
            )

        return total

    # Create order preview without placing order.

    async def preview(self):

        cart = await self.call("view_cart")

        items = cart.get("items", [])

        if not items:
            raise SafeStop("Your cart is empty.")

        await self.validate_items(items)

        data = await self.call(
            "preview_order",
            {
                "budget": self.constraints["budget"]
            }
        )

        total = data["total"]

        if total > self.constraints["budget"]:

            raise SafeStop(
                "Your final order exceeds your budget."
            )

        deadline = self.constraints[
            "max_delivery_minutes"
        ]

        if deadline is not None:

            eta = data.get(
                "estimated_delivery_minutes"
            )

            if eta is None or eta > deadline:

                raise SafeStop(
                    "The final delivery estimate exceeds "
                    "your requested time."
                )

        self.state.update_from_tool(
            "preview_order", data
        )

        self.extra_approval = False

        lines = ["Order preview:", ""]

        for item in items:

            lines.append(
                f"- {item['dish_name']} "
                f"x {item['quantity']}"
            )

        lines.extend([
            "",
            f"Total: Rs {total}",
            "Estimated delivery: "
            f"{data.get('estimated_delivery_minutes')} minutes",
            "",
            "Reply YES to confirm this order."
        ])

        if data.get("requires_extra_confirmation"):

            lines.append(
                "Additional confirmation will be required."
            )

        return "\n".join(lines), data

    # Order placement requires explicit user approval.

    async def confirm(self, message):

        preview = self.state.pending_confirmation

        if not preview:

            raise SafeStop(
                "There is no pending order preview. "
                "Please preview your order first."
            )

        cart = await self.call("view_cart")

        if (
            cart.get("version") is None
            or cart.get("version")
            != preview.get("cart_version")
        ):

            self.state.invalidate_confirmation()
            self.extra_approval = False

            raise SafeStop(
                "Your cart changed. Please preview it again."
            )

        await self.validate_items(
            cart.get("items", [])
        )

        if preview["total"] > self.constraints["budget"]:

            self.state.invalidate_confirmation()

            raise SafeStop(
                "The order exceeds your budget."
            )

        expensive = (
            preview.get("requires_extra_confirmation")
            or preview["total"] > 2000
        )

        if expensive and not self.extra_approval:

            self.extra_approval = True

            return (
                f"Your order costs Rs {preview['total']}. "
                "Please reply CONFIRM EXPENSIVE ORDER "
                "to approve this amount.",
                preview
            )

        if (
            expensive
            and message != "confirm expensive order"
        ):

            raise SafeStop(
                "Please reply CONFIRM EXPENSIVE ORDER."
            )

        confirmation_id = preview["confirmation_id"]

        self.state.invalidate_confirmation()
        self.extra_approval = False

        data = await self.call(
            "place_order",
            {
                "confirmation_id": confirmation_id,
                "confirmed": True,
                "extra_confirmed": bool(expensive)
            }
        )

        self.state.update_from_tool(
            "place_order", data
        )

        order_id = (
            data.get("order_id")
            or data.get("id")
        )

        self.state.active_order_id = order_id

        return (
            "Order placed successfully!\n"
            f"Order ID: {order_id}\n"
            f"Status: {data.get('status', 'PLACED')}",
            data
        )


    async def suggest_swap(self, old_name, target):

        cart = await self.call("view_cart")

        items = cart.get("items", [])

        old_name = re.sub(
            r"^(?:the|my)\s+",
            "",
            old_name.strip().casefold()
        )

        matching = [
            item for item in items
            if old_name in item["dish_name"].casefold()
        ]

        if old_name in {"it", "this", "that"}:
            matching = items if len(items) == 1 else []

        if len(matching) != 1:
            raise SafeStop(
                "Which specific cart dish would you "
                "like to replace?"
            )

        old = matching[0]

        other_total = sum(
            item["total_price"]
            for item in items
            if item["id"] != old["id"]
        )

        budget = (
            self.constraints["budget"] - other_total
        )

        if budget < 1:
            raise SafeStop(
                "There is no remaining budget "
                "for a replacement."
            )

        constraints = dict(self.constraints)
        constraints["spice"] = None

        args = {
            "restaurant_id": old["restaurant_id"],
            "quantity": old["quantity"],
            "budget": self.constraints["budget"],
            "allergens": self.constraints["allergens"],
            "strict_spice": False,
            "limit": 50
        }

        deadline = self.constraints[
            "max_delivery_minutes"
        ]

        if deadline is not None:
            args["max_delivery_minutes"] = deadline

        less_spicy = bool(re.search(
            r"\b(?:less spicy|milder|less hot)\b",
            target,
            re.IGNORECASE
        ))

        old_level = None

        if less_spicy:

            current = await self.call(
                "recommend_food",
                {
                    **args,
                    "dish_name": old["dish_name"]
                }
            )

            previous = next(
                (
                    dish for dish in current.get(
                        "recommendations", []
                    )
                    if dish["dish_id"] == old["dish_id"]
                ),
                None
            )

            if previous is None:
                raise SafeStop(
                    "I could not verify the original "
                    "dish's spice level."
                )

            old_level = previous.get("spice_level")

            if old_level is None:
                raise SafeStop(
                    "The original spice level is unknown."
                )

        else:
            args["dish_name"] = re.sub(
                r"^(?:a|an|the)\s+",
                "",
                target.strip()
            )

        args["budget"] = budget

        result = await self.call(
            "recommend_food", args
        )

        constraints["budget"] = budget

        candidates = (
            self.guardrails.validate_recommendations(
                result.get("recommendations", []),
                constraints
            )
        )

        safe = []

        for candidate in candidates:

            if candidate["dish_id"] == old["dish_id"]:
                continue

            if less_spicy:

                level = candidate.get("spice_level")

                if level is None or level >= old_level:
                    continue

            safe.append(candidate)

        safe = safe[:5]

        if not safe:

            raise SafeStop(
                "No suitable replacement was found "
                "within your current constraints. "
                "Your original cart is unchanged."
            )

        self.pending_swap = {
            "item_id": old["id"],
            "quantity": old["quantity"],
            "version": cart["version"],
            "options": safe,
            "relax_spice": less_spicy
        }

        result["recommendations"] = safe
        result["returned_dishes"] = len(safe)

        self.state.update_from_tool(
            "recommend_food", result
        )

        response = [
            "Choose a replacement:",
            ""
        ]

        for i, dish in enumerate(safe, 1):

            response.append(
                f"{i}. {dish['dish_name']} "
                f"- Rs {dish['total_price']}"
            )

        response.extend([
            "",
            "Reply SWAP OPTION 1, "
            "or another option number.",
            "Your cart has not changed yet."
        ])

        return "\n".join(response), result


    async def execute_swap(self, index):

        pending = getattr(
            self, "pending_swap", None
        )

        if not pending:
            raise SafeStop(
                "Please request a replacement first."
            )

        if not 1 <= index <= len(pending["options"]):
            raise SafeStop(
                "Choose a valid swap option."
            )

        cart = await self.call("view_cart")

        if cart["version"] != pending["version"]:

            self.pending_swap = None

            raise SafeStop(
                "Your cart changed. Please request "
                "the replacement again."
            )

        candidate = pending["options"][index - 1]

        projected = [
            item for item in cart["items"]
            if item["id"] != pending["item_id"]
        ]

        existing = next(
            (
                item for item in projected
                if item["dish_id"] == candidate["dish_id"]
            ),
            None
        )

        if existing is not None:

            existing["quantity"] += pending["quantity"]

        else:

            projected.append({
                **candidate,
                "quantity": pending["quantity"]
            })

        previous_spice = self.constraints["spice"]

        if pending["relax_spice"]:
            self.constraints["spice"] = None

        try:

            await self.validate_items(projected)

            data = await self.call(
                "swap_cart_item",
                {
                    "item_id": pending["item_id"],
                    "dish_id": candidate["dish_id"],
                    "expected_version": pending["version"],
                    "budget": self.constraints["budget"]
                }
            )

        except Exception:

            self.constraints["spice"] = previous_spice
            raise

        self.pending_swap = None

        self.state.invalidate_confirmation()

        self.state.update_from_tool(
            "view_cart", data
        )

        return (
            "Dish replaced successfully.\n\n"
            + self.response_builder.build(
                "view_cart", data
            ),
            data
        )

    async def chat(self, message):

        async with self.lock:

            return await self.process_message(
                message
            )

    # Main conversational execution loop.

    async def process_message(self, message):

        start = time.perf_counter()
        self.trace = []

        self.state.add_message(
            "user", message
        )

        normalized = re.sub(
            r"[^\w\s]",
            "",
            message.lower()
        ).strip()

        normalized = " ".join(
            normalized.split()
        )

        try:

            # Confirmation is determined in code,
            # never from a generated model decision.

            if normalized in self.APPROVALS:

                response, data = await self.confirm(
                    normalized
                )

                return self.finish(
                    response, start, data
                )

            # Any new request invalidates old approval.

            self.state.invalidate_confirmation()
            self.extra_approval = False

            if normalized in {
                "no",
                "no thanks",
                "do not order"
            }:

                return self.finish(
                    "No order was placed.",
                    start
                )


            swap_option = re.fullmatch(
                r"(?:swap|replace)\s+option\s+(\d+)",
                normalized
            )

            if swap_option:

                response, data = await self.execute_swap(
                    int(swap_option.group(1))
                )

                return self.finish(
                    response, start, data
                )

            if getattr(self, "pending_swap", None):

                if normalized.startswith("add "):

                    raise SafeStop(
                        "To replace your existing dish, "
                        "reply SWAP OPTION followed "
                        "by its number."
                    )

                self.pending_swap = None

            replacement = re.fullmatch(
                r"(?:swap|replace)\s+(.+?)"
                r"\s+(?:for|with)\s+(.+)",
                normalized
            )

            if replacement:

                response, data = await self.suggest_swap(
                    replacement.group(1),
                    replacement.group(2)
                )

                return self.finish(
                    response, start, data
                )

            # Deterministic handling for simple commands.

            if re.fullmatch(
                r"add (?:the )?"
                r"(?:first|second|third|fourth|fifth)"
                r"(?: one)?(?: to (?:my |the )?cart)?",
                normalized
            ) or re.fullmatch(
                r"add (?:option|dish|number) \d+",
                normalized
            ):

                intent = {
                    "intent": "add_to_cart"
                }

            elif re.fullmatch(
                r"make it (one|two|three|four|five|\d+)",
                normalized
            ):

                intent = {
                    "intent": "update_cart_item",
                    "quantity": self.number_value(
                        normalized.split()[-1]
                    )
                }

            elif normalized in {
                "order it",
                "order this",
                "checkout",
                "preview order",
                "place order"
            }:

                intent = {
                    "intent": "preview_order"
                }

            elif normalized in {
                "show cart",
                "show my cart",
                "view cart"
            }:

                intent = {
                    "intent": "view_cart"
                }

            elif normalized in {
                "clear cart",
                "clear my cart",
                "empty cart"
            }:

                intent = {
                    "intent": "clear_cart"
                }

            else:

                parsed = await asyncio.to_thread(
                    self.parser.parse,
                    message
                )

                if not parsed["success"]:

                    raise SafeStop(
                        "Could you clarify your request?"
                    )

                intent = parsed["intent"]

                self.trace.append({
                    "stage": "intent_extraction",
                    "intent": intent,
                    "metrics": parsed.get("metrics")
                })

            action = intent["intent"]


            # Preserve existing diet unless the customer
            # explicitly mentions a dietary preference.

            explicit_diet = re.search(
                r"\b(?:jain|veg|vegetarian|nonveg|"
                r"non[\s-]+veg(?:etarian)?|"
                r"eggetarian|egg[\s-]+vegetarian)\b",
                message,
                re.IGNORECASE
            )

            no_meat = re.search(
                r"\b(?:no meat|without meat|meat[\s-]+free)\b",
                message,
                re.IGNORECASE
            )

            if no_meat:

                intent["diet"] = "veg"

            elif not explicit_diet:

                intent["diet"] = None

            # Dietary protection.

            ranks = {
                "jain": 0,
                "veg": 1,
                "eggetarian": 2,
                "nonveg": 3
            }

            if intent.get("diet") is not None:

                diet = intent["diet"]

                if diet not in ranks:

                    raise SafeStop(
                        "Invalid dietary preference."
                    )

                if (
                    ranks[diet]
                    > ranks[self.state.profile_diet]
                ):

                    raise SafeStop(
                        "That request conflicts with "
                        "your saved dietary preference."
                    )

                # Do not silently weaken stricter
                # requirements established previously.

                if (
                    ranks[diet]
                    > ranks[self.constraints["diet"]]
                ):

                    raise SafeStop(
                        "This conflicts with your current "
                        "dietary requirements."
                    )

            # Prevent invented budgets on follow-up turns.

            if not re.search(
                r"(?:under|within|budget|below|upto|"
                r"up to|rs|rupees|₹)\s*[:.]?\s*\d+"
                r"|\d+\s*(?:rupees|rs)",
                message.lower()
            ):

                intent["budget"] = None


            # Distinguish new food discovery from checkout.
            # A customer saying "order something spicy"
            # is requesting discovery, not an empty-cart
            # checkout operation.


            # Extract explicitly named restaurants from
            # user instructions, not restaurant descriptions.

            restaurant_match = re.search(
                r"\b(?:order|get|find|food|something)"
                r"\s+from\s+(.+?)"
                r"(?=\s+(?:under|within|below|without)\b|"
                r"[,;.!?\n]|$)",
                message,
                re.IGNORECASE
            )

            if restaurant_match and action in (
                "preview_order",
                "recommend_food"
            ):

                intent["restaurant_name"] = (
                    restaurant_match.group(1).strip()
                )

            # Recover explicitly stated serving quantities
            # when the local model misses them.

            if action in (
                "recommend_food",
                "preview_order"
            ):

                quantity_match = re.search(
                    r"\bfor\s+(one|two|three|four|five)"
                    r"\b(?!\s+(?:minutes?|hours?|"
                    r"rupees|rs)\b)",
                    normalized
                )

                if quantity_match:

                    intent["quantity"] = (
                        self.number_value(
                            quantity_match.group(1)
                        )
                    )

                people_match = re.search(
                    r"\bfor\s+(\d+)\s+"
                    r"(?:people|persons|guests)\b",
                    normalized
                )

                if people_match:

                    quantity = int(
                        people_match.group(1)
                    )

                    if not 1 <= quantity <= 100:
                        raise SafeStop(
                            "Please specify between "
                            "1 and 100 portions."
                        )

                    intent["quantity"] = quantity

                # Normalize common plural food names.

                if intent.get("dish_name"):

                    intent["dish_name"] = re.sub(
                        r"\bbiryanis\b",
                        "biryani",
                        intent["dish_name"],
                        flags=re.IGNORECASE
                    )

            checkout_reference = bool(re.search(
                r"\b(?:checkout|preview)\b|"
                r"\border (?:it|this|that|my cart|the cart)\b|"
                r"\bplace (?:my |the )?order\b",
                normalized
            ))

            food_discovery = (
                bool(re.search(
                    r"\b(?:something|food|meal|lunch|"
                    r"dinner|breakfast|snack|dessert)\b",
                    normalized
                ))
                or any(
                    intent.get(key) is not None
                    for key in (
                        "dish_name",
                        "cuisine",
                        "restaurant_name",
                        "spice",
                        "max_delivery_minutes"
                    )
                )
            )

            if (
                action == "preview_order"
                and food_discovery
                and not checkout_reference
            ):

                action = "recommend_food"
                intent["intent"] = "recommend_food"

                self.trace.append({
                    "stage": "routing_correction",
                    "original_action": "preview_order",
                    "corrected_action": "recommend_food",
                    "reason": "New food discovery request"
                })

            self.state.merge_constraints(intent)

            # Recommendation.

            if action == "recommend_food":

                data = await self.recommend(intent)

                response = self.response_builder.build(
                    "recommend_food",
                    data
                )

                return self.finish(
                    response, start, data
                )

            # Add dish to cart.

            elif action == "add_to_cart":

                if not normalized.startswith("add "):

                    raise SafeStop(
                        "Please explicitly say which dish to add."
                    )

                dish = self.find_recommendation(
                    message.lower()
                )

                quantity = (
                    intent.get("quantity")
                    or dish.get("quantity")
                    or 1
                )

                cart = await self.call(
                    "view_cart"
                )

                items = [
                    dict(item)
                    for item in cart.get("items", [])
                ]

                existing = next(
                    (
                        item for item in items
                        if item["dish_id"] == dish["dish_id"]
                    ),
                    None
                )

                if existing:

                    existing["quantity"] += quantity

                else:

                    items.append({
                        **dish,
                        "quantity": quantity
                    })

                await self.validate_items(items)

                data = await self.call(
                    "add_to_cart",
                    {
                        "dish_id": dish["dish_id"],
                        "quantity": quantity
                    }
                )

                tool = "add_to_cart"

            # Modify quantity.

            elif action == "update_cart_item":

                cart = await self.call(
                    "view_cart"
                )

                item = self.choose_cart_item(
                    cart,
                    normalized
                )

                quantity = intent.get("quantity")

                if not quantity:

                    raise SafeStop(
                        "What quantity would you like?"
                    )

                items = [
                    {
                        **i,
                        "quantity": (
                            quantity
                            if i["id"] == item["id"]
                            else i["quantity"]
                        )
                    }
                    for i in cart["items"]
                ]

                await self.validate_items(items)

                data = await self.call(
                    "update_cart_item",
                    {
                        "item_id": item["id"],
                        "quantity": quantity
                    }
                )

                tool = "update_cart_item"

            # Remove cart item.

            elif action == "remove_cart_item":

                if not normalized.startswith("remove "):

                    raise SafeStop(
                        "Please specify which item to remove."
                    )

                cart = await self.call(
                    "view_cart"
                )

                item = self.choose_cart_item(
                    cart,
                    normalized
                )

                data = await self.call(
                    "remove_cart_item",
                    {"item_id": item["id"]}
                )

                tool = "remove_cart_item"

            # Empty the cart.

            elif action == "clear_cart":

                if normalized not in {
                    "clear cart",
                    "clear my cart",
                    "empty cart"
                }:

                    raise SafeStop(
                        "Please explicitly say CLEAR CART."
                    )

                data = await self.call(
                    "clear_cart"
                )

                tool = "clear_cart"

            # Order preview.

            elif action == "preview_order":

                response, data = await self.preview()

                return self.finish(
                    response, start, data
                )

            elif action == "confirm_order":

                raise SafeStop(
                    "Please reply YES to an active order preview."
                )

            # Order cancellation.

            elif action == "cancel_order":

                if normalized not in {
                    "cancel order",
                    "cancel my order",
                    "cancel this order"
                }:

                    raise SafeStop(
                        "Please explicitly confirm the cancellation."
                    )

                if not self.state.active_order_id:

                    raise SafeStop(
                        "Which order would you like to cancel?"
                    )

                data = await self.call(
                    "cancel_order",
                    {
                        "order_id":
                            self.state.active_order_id
                    }
                )

                return self.finish(
                    f"Order status: {data.get('status')}",
                    start,
                    data
                )

            # Read-only operations.

            else:

                route = self.router.route(
                    intent,
                    self.state.get_routing_context()
                )

                if route["action"] != "tool_call":

                    raise SafeStop(
                        route.get("message")
                        or "Could you clarify your request?"
                    )

                decision = (
                    self.guardrails.validate_route(
                        route
                    )
                )

                if not decision["allowed"]:

                    raise SafeStop(
                        decision["reason"]
                    )

                tool = route["tool"]

                data = await self.call(
                    tool,
                    route["arguments"]
                )

            self.state.update_from_tool(
                tool,
                data
            )

            if tool in {
                "add_to_cart",
                "update_cart_item",
                "remove_cart_item",
                "clear_cart"
            }:

                response = self.response_builder.build(
                    "view_cart",
                    data
                )

            else:

                response = self.response_builder.build(
                    tool,
                    data
                )

            return self.finish(
                response,
                start,
                data
            )

        except SafeStop as error:

            return self.finish(
                str(error),
                start,
                success=False
            )

        except Exception as error:

            self.trace.append({
                "stage": "error",
                "error_type": type(error).__name__
            })

            return self.finish(
                "I could not complete the request. "
                "Check your cart or order status before retrying.",
                start,
                success=False
            )
