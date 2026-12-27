
import test from "node:test";
import assert from "node:assert/strict";
import { getMealSuggestions } from "./mealTiming.js";

const cases = [
    ["06:00:00", "Breakfast"],
    ["10:59:00", "Breakfast"],
    ["11:00:00", "Lunch"],
    ["14:59:00", "Lunch"],
    ["15:00:00", "Evening snacks"],
    ["17:59:00", "Evening snacks"],
    ["18:00:00", "Dinner"],
    ["22:59:00", "Dinner"],
    ["23:00:00", "Late-night cravings"],
    ["00:00:00", "Late-night cravings"],
    ["05:59:00", "Late-night cravings"]
];

for (const [time, expected] of cases) {
    test(`${time} IST selects ${expected}`, () => {
        const now = new Date(
            `2026-12-27T${time}+05:30`
        );

        const result = getMealSuggestions(now);

        assert.equal(result.period, expected);
        assert.equal(result.prompts.length, 3);

        assert.ok(
            result.prompts.every(
                prompt => prompt.startsWith("Find ")
            )
        );
    });
}
