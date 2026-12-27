class ResponseBuilder:

    def build(
        self,
        tool: str,
        data
    ) -> str:

        if tool == "recommend_food":

            return self.recommendations(data)

        if tool == "search_restaurants":

            return self.restaurants(data)

        if tool == "get_menu":

            return self.menu(data)

        if tool == "view_cart":

            return self.cart(data)

        if tool == "track_order":

            return (
                f"Your order status is "
                f"{data.get('status', 'Unavailable')}."
            )

        if tool == "get_order_history":

            return (
                f"You have "
                f"{data.get('total_orders', 0)} "
                f"previous orders."
            )

        return "Request completed."

    def recommendations(self, data) -> str:

        dishes = data.get(
            "recommendations", []
        )

        if not dishes:

            return (
                "I could not find food matching "
                "all your current requirements. "
                "Would you like to change your "
                "budget or delivery preference?"
            )

        lines = [
            "Here are some options matching "
            "your requirements:"
        ]

        for index, dish in enumerate(
            dishes, start=1
        ):

            lines.append(
                f"\n{index}. "
                f"{dish['dish_name']}"
            )

            lines.append(
                f"Restaurant: "
                f"{dish['restaurant_name']}"
            )

            lines.append(
                f"Price: Rs. "
                f"{dish['total_price']}"
            )

            lines.append(
                f"Rating: "
                f"{dish['dish_rating']}/5"
            )

            delivery = dish.get("delivery")

            if delivery:

                lines.append(
                    f"Estimated delivery: "
                    f"{delivery['delivery_minutes']} "
                    f"minutes"
                )

        lines.append(
            "\nWhich option would you prefer?"
        )

        return "\n".join(lines)

    def restaurants(self, data) -> str:

        restaurants = (
            data if isinstance(data, list)
            else data.get("restaurants", [])
        )

        if not restaurants:

            return "No matching restaurants found."

        lines = ["Matching restaurants:"]

        for index, restaurant in enumerate(
            restaurants, start=1
        ):

            lines.append(
                f"{index}. "
                f"{restaurant['name']} | "
                f"{restaurant['cuisine']} | "
                f"Rating: {restaurant['rating']}/5"
            )

        return "\n".join(lines)

    def menu(self, data) -> str:

        dishes = (
            data if isinstance(data, list)
            else data.get("dishes", [])
        )

        if not dishes:

            return "No matching menu items found."

        lines = ["Available menu items:"]

        for index, dish in enumerate(
            dishes, start=1
        ):

            lines.append(
                f"{index}. "
                f"{dish['name']} - "
                f"Rs. {dish['price']}"
            )

        return "\n".join(lines)

    def cart(self, data) -> str:

        items = data.get("items", [])

        if not items:

            return "Your cart is currently empty."

        lines = ["Your cart:"]

        for item in items:

            lines.append(
                f"{item['dish_name']} x "
                f"{item['quantity']} - "
                f"Rs. {item['total_price']}"
            )

        lines.append(
            f"\nSubtotal: Rs. "
            f"{data['subtotal']}"
        )

        for warning in data.get(
            "warnings", []
        ):

            lines.append(
                f"Note: {warning}"
            )

        return "\n".join(lines)