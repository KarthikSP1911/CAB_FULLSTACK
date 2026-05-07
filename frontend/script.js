document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('predictionForm');
    const predictBtn = document.getElementById('predictBtn');
    const btnText = predictBtn.querySelector('.btn-text');
    const loader = document.getElementById('loader');
    const resultCard = document.getElementById('resultCard');
    const predictedFareElem = document.getElementById('predictedFare');
    const rideInfoElem = document.getElementById('rideInfo');

    // Update rating labels on input
    const updateRating = (id, valId) => {
        const input = document.getElementById(id);
        const span = document.getElementById(valId);
        input.addEventListener('input', (e) => {
            span.textContent = e.target.value;
        });
    };

    updateRating('customer_rating', 'customerRatingVal');
    updateRating('driver_ratings', 'driverRatingVal');

    // Set default datetime to now
    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    document.getElementById('ride_time').value = now.toISOString().slice(0, 16);

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        // Show loading state
        btnText.style.display = 'none';
        loader.style.display = 'block';
        predictBtn.disabled = true;
        resultCard.classList.add('hidden');

        const formData = {
            ride_distance: parseFloat(document.getElementById('ride_distance').value),
            vehicle_type: document.getElementById('vehicle_type').value,
            payment_method: document.getElementById('payment_method').value,
            customer_rating: parseInt(document.getElementById('customer_rating').value),
            driver_ratings: parseInt(document.getElementById('driver_ratings').value),
            surge: parseFloat(document.getElementById('surge').value),
            ride_time: document.getElementById('ride_time').value
        };

        try {
            const response = await fetch('/predict', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(formData)
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Failed to get prediction');
            }

            const result = await response.json();

            // Display results with animation
            predictedFareElem.textContent = result.predicted_fare;
            rideInfoElem.textContent = `Estimation for ${formData.vehicle_type} over ${formData.ride_distance}km.`;
            
            resultCard.classList.remove('hidden');
            resultCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

        } catch (error) {
            console.error('Error:', error);
            alert('Error: ' + error.message);
        } finally {
            // Restore button state
            btnText.style.display = 'block';
            loader.style.display = 'none';
            predictBtn.disabled = false;
        }
    });
});
