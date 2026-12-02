(() => {
    const grid = document.getElementById("restaurant-grid");
    const nearbyButton = document.getElementById("nearby-button");
    const resetButton = document.getElementById("nearby-reset");
    const status = document.getElementById("location-status");

    if (!grid || !nearbyButton || !resetButton || !status) {
        return;
    }

    const cards = Array.from(grid.children);
    const originalOrder = new Map(cards.map((card, index) => [card, index]));

    function distanceInKilometres(lat1, lon1, lat2, lon2) {
        const toRadians = (degrees) => (degrees * Math.PI) / 180;
        const latitudeDelta = toRadians(lat2 - lat1);
        const longitudeDelta = toRadians(lon2 - lon1);
        const haversine = Math.min(1, Math.max(0,
            Math.sin(latitudeDelta / 2) ** 2 +
                Math.cos(toRadians(lat1)) *
                    Math.cos(toRadians(lat2)) *
                    Math.sin(longitudeDelta / 2) ** 2
        ));

        return 6371 * 2 * Math.atan2(Math.sqrt(haversine), Math.sqrt(1 - haversine));
    }

    function clearDistances() {
        cards.forEach((card) => {
            const badge = card.querySelector(".distance-pill");
            badge.hidden = true;
            badge.textContent = "";
        });
    }

    nearbyButton.addEventListener("click", () => {
        if (!navigator.geolocation) {
            status.textContent = "Your browser does not support location. You can still browse all restaurants.";
            return;
        }

        nearbyButton.disabled = true;
        status.textContent = "Waiting for your location permission...";

        navigator.geolocation.getCurrentPosition(
            ({ coords }) => {
                const locatedCards = cards
                    .map((card) => {
                        const rawLatitude = card.dataset.lat.trim();
                        const rawLongitude = card.dataset.lon.trim();
                        if (!rawLatitude || !rawLongitude) {
                            return null;
                        }

                        const latitude = Number(rawLatitude);
                        const longitude = Number(rawLongitude);
                        if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
                            return null;
                        }

                        return {
                            card,
                            distance: distanceInKilometres(
                                coords.latitude,
                                coords.longitude,
                                latitude,
                                longitude
                            ),
                        };
                    })
                    .filter(Boolean)
                    .sort((first, second) => first.distance - second.distance);
                const locatedCardSet = new Set(
                    locatedCards.map(({ card }) => card)
                );

                locatedCards.forEach(({ card, distance }) => {
                    const badge = card.querySelector(".distance-pill");
                    badge.textContent = `${distance.toFixed(1)} km away`;
                    badge.hidden = false;
                    grid.append(card);
                });
                cards
                    .filter((card) => !locatedCardSet.has(card))
                    .forEach((card) => grid.append(card));

                if (locatedCards.length) {
                    status.textContent =
                        "Sorted by distance. Your location stays in this browser and is not sent to us.";
                    resetButton.hidden = false;
                } else {
                    status.textContent = "Nearby distances are not available for these restaurants yet.";
                }
                nearbyButton.disabled = false;
            },
            (error) => {
                const messages = {
                    1: "Location permission was not granted. You can still browse and filter restaurants.",
                    2: "Your location could not be determined. Try again or browse all restaurants.",
                    3: "Location took too long to respond. Try again when you have a clearer signal.",
                };
                status.textContent =
                    messages[error.code] || "Location is unavailable. You can still browse all restaurants.";
                nearbyButton.disabled = false;
            },
            { enableHighAccuracy: false, maximumAge: 60000, timeout: 10000 }
        );
    });

    resetButton.addEventListener("click", () => {
        clearDistances();
        cards
            .slice()
            .sort((first, second) => originalOrder.get(first) - originalOrder.get(second))
            .forEach((card) => grid.append(card));
        resetButton.hidden = true;
        status.textContent =
            "Location is optional. We only use it in your browser to sort nearby restaurants.";
    });
})();
