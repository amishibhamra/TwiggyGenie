
export function getMealSuggestions(now = new Date()) {

    const hour = Number(
        new Intl.DateTimeFormat("en-GB", {
            timeZone: "Asia/Kolkata",
            hour: "2-digit",
            hourCycle: "h23"
        }).format(now)
    );

    if (hour >= 6 && hour < 11) {
        return {
            period: "Breakfast",
            description: "Start your morning with something delicious.",
            prompts: [
                "Find poha",
                "Find idli",
                "Find dosa"
            ]
        };
    }

    if (hour >= 11 && hour < 15) {
        return {
            period: "Lunch",
            description: "Take a break for a satisfying lunch.",
            prompts: [
                "Find a thali",
                "Find biryani",
                "Find a rice bowl"
            ]
        };
    }

    if (hour >= 15 && hour < 18) {
        return {
            period: "Evening snacks",
            description: "Something tasty for your evening break.",
            prompts: [
                "Find samosa",
                "Find bhel puri",
                "Find sandwiches"
            ]
        };
    }

    if (hour >= 18 && hour < 23) {
        return {
            period: "Dinner",
            description: "Discover something satisfying for dinner.",
            prompts: [
                "Find a thali",
                "Find paneer dishes",
                "Find biryani"
            ]
        };
    }

    return {
        period: "Late-night cravings",
        description: "Explore food from restaurants currently available.",
        prompts: [
            "Find sandwiches",
            "Find noodles",
            "Find light snacks"
        ]
    };
}
