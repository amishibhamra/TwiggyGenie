from backend.agent.schemas import FoodIntent


class ToolRouter:

    @staticmethod
    def tool_call(
        tool: str,
        arguments: dict | None = None
    ) -> dict:

        return {
            "action": "tool_call",
            "tool": tool,
            "arguments": {
                key: value
                for key, value in (
                    arguments or {}
                ).items()
                if value is not None
            },
            "message": None
        }

    @staticmethod
    def clarify(message: str) -> dict:

        return {
            "action": "clarify",
            "tool": None,
            "arguments": {},
            "message": message
        }

    @staticmethod
    def approval_required() -> dict:

        return {
            "action": "approval_required",
            "tool": None,
            "arguments": {},
            "message": (
                "Order confirmation must be "
                "validated before placement."
            )
        }

    @staticmethod
    def policy_required(message: str) -> dict:

        return {
            "action": "policy_required",
            "tool": None,
            "arguments": {},
            "message": message
        }

    def route(
        self,
        intent_data: dict,
        context: dict | None = None
    ) -> dict:

        intent = FoodIntent.model_validate(
            intent_data
        )

        context = context or {}

        action = intent.intent

        # Discovery operations

        if action == "recommend_food":

            # The current recommendation API
            # enforces the saved profile diet.
            # Do not silently ignore a stricter
            # request-specific dietary constraint.

            if (
                intent.diet is not None
                and intent.diet
                != context.get("profile_diet")
            ):
                return self.policy_required(
                    "Dietary requirements must "
                    "be reconciled before searching."
                )

            return self.tool_call(
                "recommend_food",
                {
                    "budget": intent.budget,
                    "spice": intent.spice,
                    "allergens": intent.allergens,
                    "cuisine": intent.cuisine,
                    "dish_name": intent.dish_name,
                    "quantity": intent.quantity or 1,
                    "max_delivery_minutes":
                        intent.max_delivery_minutes,
                    "strict_spice":
                        intent.spice is not None,
                    "limit": 5
                }
            )

        if action == "search_restaurants":

            if (
                intent.allergens
                or intent.max_delivery_minutes
                or intent.spice
                or (
                    intent.diet is not None
                    and intent.diet
                    != context.get("profile_diet")
                )
            ):
                return self.policy_required(
                    "Restaurant search requires "
                    "additional constraint checks."
                )

            return self.tool_call(
                "search_restaurants",
                {
                    "cuisine": intent.cuisine,
                    "name": intent.restaurant_name,
                    "max_price": intent.budget,
                    "limit": 10
                }
            )

        if action == "get_menu":

            restaurant_id = context.get(
                "selected_restaurant_id"
            )

            if not restaurant_id:

                return self.clarify(
                    "Which restaurant's menu "
                    "would you like to see?"
                )

            if (
                intent.allergens
                or intent.max_delivery_minutes
                or intent.spice
                or (
                    intent.diet is not None
                    and intent.diet
                    != context.get("profile_diet")
                )
            ):
                return self.policy_required(
                    "Menu results require "
                    "additional constraint checks."
                )

            return self.tool_call(
                "get_menu",
                {
                    "restaurant_id": restaurant_id,
                    "max_price": intent.budget
                }
            )

        # Cart operations

        if action == "view_cart":

            return self.tool_call("view_cart")

        if action == "add_to_cart":

            dish_id = context.get(
                "selected_dish_id"
            )

            if not dish_id:

                return self.clarify(
                    "Which dish would you "
                    "like to add?"
                )

            return self.tool_call(
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": intent.quantity or 1
                }
            )

        if action == "update_cart_item":

            item_id = context.get(
                "selected_cart_item_id"
            )

            if not item_id:

                return self.clarify(
                    "Which cart item would "
                    "you like to change?"
                )

            if intent.quantity is None:

                return self.clarify(
                    "What quantity would "
                    "you like?"
                )

            return self.tool_call(
                "update_cart_item",
                {
                    "item_id": item_id,
                    "quantity": intent.quantity
                }
            )

        if action == "remove_cart_item":

            item_id = context.get(
                "selected_cart_item_id"
            )

            if not item_id:

                return self.clarify(
                    "Which item would you "
                    "like to remove?"
                )

            return self.tool_call(
                "remove_cart_item",
                {"item_id": item_id}
            )

        if action == "clear_cart":

            return self.tool_call("clear_cart")

        # Order operations

        if action == "preview_order":

            return self.tool_call(
                "preview_order",
                {
                    "budget": intent.budget
                }
            )

        if action == "confirm_order":

            # Never generate a place_order
            # call from model intent alone.

            return self.approval_required()

        if action == "track_order":

            order_id = context.get(
                "active_order_id"
            )

            if not order_id:

                return self.clarify(
                    "Which order would you "
                    "like to track?"
                )

            return self.tool_call(
                "track_order",
                {"order_id": order_id}
            )

        if action == "cancel_order":

            order_id = context.get(
                "active_order_id"
            )

            if not order_id:

                return self.clarify(
                    "Which order would you "
                    "like to cancel?"
                )

            return self.tool_call(
                "cancel_order",
                {"order_id": order_id}
            )

        if action == "get_order_history":

            return self.tool_call(
                "get_order_history"
            )

        if action == "clarify":

            return self.clarify(
                intent.clarification_question
                or "What would you like to eat?"
            )

        # Safe fallback for general or
        # ambiguous customer messages.

        return self.clarify(
            "What kind of food would you "
            "like, or how can I help "
            "with your order?"
        )