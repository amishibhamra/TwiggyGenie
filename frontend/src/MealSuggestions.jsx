
import React, { useState, useEffect } from "react";
import { getMealSuggestions } from "./mealTiming.js";

export default function MealSuggestions({ send, busy }) {

    const [meal, setMeal] = useState(
        () => getMealSuggestions()
    );

    useEffect(() => {

        const timer = setInterval(() => {
            setMeal(getMealSuggestions());
        }, 60000);

        return () => clearInterval(timer);

    }, []);

    return (
        <div className="meal-suggestions">

            <div className="meal-suggestions-heading">
                <strong>{meal.period} picks</strong>
                <span>Based on local time</span>
            </div>

            <p>{meal.description}</p>

            <div className="meal-suggestions-buttons">
                {meal.prompts.map(prompt => (
                    <button
                        key={prompt}
                        type="button"
                        disabled={busy}
                        onClick={() => send(prompt)}
                    >
                        {prompt}
                    </button>
                ))}
            </div>

        </div>
    );
}
