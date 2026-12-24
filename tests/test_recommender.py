import unittest

from backend.engine.recommender import (
    RecommendationEngine
)


class TestRecommendationEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.engine = RecommendationEngine()

    def search(self, **kwargs):

        params = {
            "city": "Bengaluru",
            "diet": "veg",
            "budget": 500,
            "limit": 3000
        }

        params.update(kwargs)

        return self.engine.recommend(
            **params
        )["recommendations"]

    def test_dataset_loaded(self):

        self.assertEqual(
            len(self.engine.dishes), 3000
        )

        self.assertEqual(
            len(self.engine.restaurants), 120
        )

    def test_vegetarian(self):

        results = self.search()

        self.assertTrue(results)

        for dish in results:

            self.assertEqual(
                dish["veg_type"], "veg"
            )

    def test_jain(self):

        results = self.search(diet="jain")

        self.assertTrue(results)

        for dish in results:

            self.assertTrue(
                dish["jain_friendly"]
            )

            self.assertEqual(
                dish["veg_type"], "veg"
            )

    def test_eggetarian(self):

        results = self.search(
            diet="eggetarian"
        )

        self.assertTrue(results)

        for dish in results:

            self.assertIn(
                dish["veg_type"],
                ["veg", "egg"]
            )

    def test_peanut_allergy(self):

        results = self.search(
            allergens=["peanut"]
        )

        self.assertTrue(results)

        for dish in results:

            self.assertNotIn(
                "peanut", dish["allergens"]
            )

    def test_multiple_allergens(self):

        allergens = [
            "peanut",
            "dairy",
            "gluten"
        ]

        results = self.search(
            allergens=allergens
        )

        self.assertTrue(results)

        for dish in results:

            self.assertFalse(
                set(allergens)
                & set(dish["allergens"])
            )

    def test_budget(self):

        results = self.search(
            budget=300
        )

        self.assertTrue(results)

        for dish in results:

            self.assertLessEqual(
                dish["total_price"], 300
            )

    def test_quantity_budget(self):

        results = self.search(
            budget=500,
            quantity=2
        )

        self.assertTrue(results)

        for dish in results:

            self.assertEqual(
                dish["total_price"],
                dish["price"] * 2
            )

            self.assertLessEqual(
                dish["total_price"], 500
            )

    def test_city(self):

        results = self.search(
            city="Delhi"
        )

        self.assertTrue(results)

        for dish in results:

            self.assertEqual(
                dish["city"], "Delhi"
            )

    def test_closed_restaurants(self):

        results = self.search()

        self.assertTrue(results)

        for dish in results:

            restaurant = (
                self.engine.restaurant_map[
                    dish["restaurant_id"]
                ]
            )

            self.assertTrue(
                restaurant["is_open"]
            )

    def test_strict_spice(self):

        results = self.search(
            spice="spicy",
            strict_spice=True
        )

        self.assertTrue(results)

        for dish in results:

            self.assertGreaterEqual(
                dish["spice_level"], 4
            )

    def test_ranking(self):

        results = self.search()

        self.assertTrue(results)

        scores = [
            d["recommendation_score"]
            for d in results
        ]

        self.assertEqual(
            scores,
            sorted(scores, reverse=True)
        )

    def test_impossible_budget(self):

        results = self.search(
            budget=1
        )

        self.assertEqual(results, [])

    def test_unknown_allergen(self):

        with self.assertRaises(ValueError):

            self.search(
                allergens=["unknown_allergen"]
            )

    def test_delivery_without_coordinates(self):

        with self.assertRaises(ValueError):

            self.search(
                max_delivery_minutes=30
            )

    def test_delivery_limit(self):

        results = self.search(
            user_lat=12.9716,
            user_lng=77.5946,
            max_delivery_minutes=30
        )

        for dish in results:

            self.assertLessEqual(
                dish["delivery"]["delivery_minutes"],
                30
            )

    def test_no_description_in_output(self):

        results = self.search()

        self.assertTrue(results)

        for dish in results:

            self.assertNotIn(
                "description", dish
            )

    def test_invalid_quantity(self):

        with self.assertRaises(ValueError):

            self.search(quantity=0)


if __name__ == "__main__":

    unittest.main(verbosity=2)