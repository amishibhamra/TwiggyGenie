from dataclasses import dataclass, field

from backend.agent.config import AGENT_MAX_HISTORY


@dataclass
class ConversationState:

    profile_diet: str

    profile_allergens: list[str] = field(
        default_factory=list
    )

    profile_budget: int = 500

    history: list[dict] = field(
        default_factory=list
    )

    active_constraints: dict = field(
        default_factory=dict
    )

    recommendations: list[dict] = field(
        default_factory=list
    )

    restaurants: list[dict] = field(
        default_factory=list
    )

    selected_dish_id: str | None = None

    selected_restaurant_id: str | None = None

    selected_cart_item_id: str | None = None

    active_order_id: str | None = None

    pending_confirmation: dict | None = None

    def __post_init__(self):

        self.active_constraints = {
            "diet": self.profile_diet,
            "allergens": sorted(
                set(self.profile_allergens)
            ),
            "budget": self.profile_budget,
            "spice": None,
            "max_delivery_minutes": None
        }

    def add_message(
        self,
        role: str,
        content: str
    ):

        self.history.append({
            "role": role,
            "content": content
        })

        self.history = self.history[
            -AGENT_MAX_HISTORY:
        ]

    def merge_constraints(
        self,
        intent: dict
    ):

        for key in (
            "diet",
            "budget",
            "spice",
            "max_delivery_minutes"
        ):

            if intent.get(key) is not None:

                self.active_constraints[key] = (
                    intent[key]
                )

        allergens = set(
            self.profile_allergens
        )

        allergens.update(
            self.active_constraints.get(
                "allergens", []
            )
        )

        allergens.update(
            intent.get("allergens") or []
        )

        self.active_constraints["allergens"] = (
            sorted(allergens)
        )

    def get_routing_context(self) -> dict:

        return {
            "profile_diet": self.profile_diet,
            "selected_dish_id":
                self.selected_dish_id,
            "selected_restaurant_id":
                self.selected_restaurant_id,
            "selected_cart_item_id":
                self.selected_cart_item_id,
            "active_order_id":
                self.active_order_id
        }

    def invalidate_confirmation(self):

        self.pending_confirmation = None

    def update_from_tool(
        self,
        tool: str,
        data
    ):

        if tool == "recommend_food":

            self.recommendations = data.get(
                "recommendations", []
            )

            self.selected_dish_id = None

        elif tool == "search_restaurants":

            self.restaurants = (
                data if isinstance(data, list)
                else data.get("restaurants", [])
            )

            self.selected_restaurant_id = None

        elif tool in (
            "add_to_cart",
            "update_cart_item",
            "remove_cart_item",
            "clear_cart",
            "view_cart"
        ):

            items = data.get("items", [])

            self.selected_cart_item_id = (
                items[0]["id"]
                if len(items) == 1
                else None
            )

            if tool != "view_cart":

                self.invalidate_confirmation()

        elif tool == "preview_order":

            self.pending_confirmation = data

        elif tool == "place_order":

            self.active_order_id = data.get(
                "order_id"
            )

            self.pending_confirmation = None

    def select_dish(
        self,
        index: int
    ) -> dict:

        if not 1 <= index <= len(
            self.recommendations
        ):
            raise ValueError(
                "Invalid recommendation number."
            )

        dish = self.recommendations[index - 1]

        self.selected_dish_id = dish["dish_id"]

        return dish