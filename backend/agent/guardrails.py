READ_ONLY_TOOLS = frozenset({
    "health_check",
    "recommend_food",
    "search_restaurants",
    "get_menu",
    "view_cart",
    "track_order",
    "get_order_history"
})


class AgentGuardrails:

    def validate_route(
        self,
        route: dict
    ) -> dict:

        if route["action"] != "tool_call":

            return {
                "allowed": False,
                "reason": route.get("message")
            }

        tool = route.get("tool")

        if tool not in READ_ONLY_TOOLS:

            return {
                "allowed": False,
                "reason": (
                    "This operation requires "
                    "the secure cart or order "
                    "execution workflow."
                )
            }

        return {
            "allowed": True,
            "reason": None
        }

    def validate_recommendations(
        self,
        recommendations: list[dict],
        constraints: dict
    ) -> list[dict]:

        safe_results = []

        diet = constraints.get("diet")

        allergens = set(
            constraints.get("allergens", [])
        )

        budget = constraints.get("budget")

        deadline = constraints.get(
            "max_delivery_minutes"
        )

        spice = constraints.get("spice")

        for dish in recommendations:

            veg_type = dish.get("veg_type")

            if diet == "veg":

                if veg_type != "veg":
                    continue

            elif diet == "jain":

                if (
                    veg_type != "veg"
                    or not dish.get("jain_friendly")
                ):
                    continue

            elif diet == "eggetarian":

                if veg_type not in ("veg", "egg"):
                    continue

            dish_allergens = dish.get("allergens")

            if not isinstance(
                dish_allergens, list
            ):
                continue

            if allergens.intersection(
                dish_allergens
            ):
                continue

            total_price = dish.get("total_price")

            if budget is not None:

                if (
                    total_price is None
                    or total_price > budget
                ):
                    continue

            if deadline is not None:

                delivery = dish.get("delivery")

                if not delivery:

                    continue

                minutes = delivery.get(
                    "delivery_minutes"
                )

                if (
                    minutes is None
                    or minutes > deadline
                ):
                    continue

            if spice is not None:

                if dish.get(
                    "spice_category"
                ) != spice:

                    continue

            safe_results.append(dish)

        return safe_results