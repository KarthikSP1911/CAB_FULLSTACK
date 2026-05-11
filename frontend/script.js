document.addEventListener('DOMContentLoaded', () => {
    // Core Elements
    const predictionForm = document.getElementById('predictionForm');
    const predictBtn = document.getElementById('predictBtn');
    const loader = document.getElementById('loader');
    const btnText = predictBtn.querySelector('.btn-text');
    const resultCard = document.getElementById('resultCard');
    const rideTypeBadge = document.getElementById('rideTypeBadge');

    // Rating Sliders
    const customerRating = document.getElementById('customer_rating');
    const customerRatingVal = document.getElementById('customerRatingVal');
    const driverRatings = document.getElementById('driver_ratings');
    const driverRatingVal = document.getElementById('driverRatingVal');

    // --- Luxury DateTime Initialization ---
    const initDateTime = () => {
        const now = new Date();
        // Get local time components and format as YYYY-MM-DDTHH:MM
        const year = now.getFullYear();
        const month = String(now.getMonth() + 1).padStart(2, '0');
        const day = String(now.getDate()).padStart(2, '0');
        const hours = String(now.getHours()).padStart(2, '0');
        const minutes = String(now.getMinutes()).padStart(2, '0');
        document.getElementById('ride_time').value = `${year}-${month}-${day}T${hours}:${minutes}`;
    };
    initDateTime();

    // --- Generalized Premium Custom Select Logic ---
    const initCustomSelect = (containerId, onSelect = null) => {
        const container = document.getElementById(containerId);
        const box = container.querySelector('.select-box');
        const text = container.querySelector('span');
        const input = container.querySelector('input[type="hidden"]');
        const options = container.querySelectorAll('.option');
        const arrow = box.querySelector('i');

        box.addEventListener('click', (e) => {
            e.stopPropagation();
            
            // Close other open selects
            document.querySelectorAll('.custom-select').forEach(el => {
                if (el !== container && el.classList.contains('active')) {
                    el.classList.remove('active');
                    gsap.to(el.querySelector('.select-box i'), { rotation: 0, duration: 0.4 });
                }
            });

            container.classList.toggle('active');
            gsap.to(arrow, { 
                rotation: container.classList.contains('active') ? 180 : 0, 
                duration: 0.4,
                ease: "power2.out"
            });
        });

        options.forEach(option => {
            option.addEventListener('click', () => {
                const val = option.getAttribute('data-value');
                const label = option.textContent.trim();
                
                input.value = val;
                text.textContent = label;
                
                options.forEach(opt => opt.classList.remove('selected'));
                option.classList.add('selected');
                
                container.classList.remove('active');
                gsap.to(arrow, { rotation: 0, duration: 0.4 });

                if (onSelect) onSelect(val, label);
            });
        });
    };

    // Initialize Selects
    initCustomSelect('vehicleSelect', (val, label) => {
        rideTypeBadge.textContent = label.toUpperCase();
    });
    
    initCustomSelect('paymentSelect');

    // Close all selects on outside click
    document.addEventListener('click', () => {
        document.querySelectorAll('.custom-select').forEach(el => {
            if (el.classList.contains('active')) {
                el.classList.remove('active');
                gsap.to(el.querySelector('.select-box i'), { rotation: 0, duration: 0.4 });
            }
        });
    });

    // --- Slider Interactions ---
    const updateSlider = (slider, display) => {
        const val = parseFloat(slider.value).toFixed(1);
        display.textContent = val;
        gsap.fromTo(display, { y: -2, opacity: 0.5 }, { y: 0, opacity: 1, duration: 0.2 });
    };

    customerRating.addEventListener('input', () => updateSlider(customerRating, customerRatingVal));
    driverRatings.addEventListener('input', () => updateSlider(driverRatings, driverRatingVal));

    // --- API & Prediction Logic ---
    predictionForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        const vehicleType = document.getElementById('vehicle_type').value;
        const paymentMethod = document.getElementById('payment_method').value;

        if (!vehicleType) {
            const vehicleBox = document.querySelector('#vehicleSelect .select-box');
            gsap.to(vehicleBox, { x: 6, duration: 0.1, yoyo: true, repeat: 3, ease: "power2.inOut" });
            return;
        }

        setLoadingState(true);

        const formData = {
            ride_distance: Math.max(0, parseFloat(document.getElementById('ride_distance').value)),
            vehicle_type: vehicleType,
            payment_method: paymentMethod,
            customer_rating: Math.max(1, parseFloat(customerRating.value)),
            driver_ratings: Math.max(1, parseFloat(driverRatings.value)),
            surge: Math.max(0, parseFloat(document.getElementById('surge').value)),
            ride_time: document.getElementById('ride_time').value
        };

        try {
            const response = await fetch('/predict', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(formData)
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Service Error');
            }

            const data = await response.json();
            showResults(data, formData);

        } catch (error) {
            console.error('Error:', error);
            notify(error.message, 'error');
        } finally {
            setLoadingState(false);
        }
    });

    const setLoadingState = (isLoading) => {
        if (isLoading) {
            predictBtn.disabled = true;
            loader.style.display = 'block';
            btnText.textContent = 'Analyzing...';
            gsap.to(predictBtn, { scale: 0.97, duration: 0.2 });
        } else {
            predictBtn.disabled = false;
            loader.style.display = 'none';
            btnText.textContent = 'Generate Fare Intelligence';
            gsap.to(predictBtn, { scale: 1, duration: 0.5, ease: "elastic.out(1, 0.4)" });
        }
    };

    const showResults = (data, inputs) => {
        resultCard.classList.remove('hidden');
        
        // Framer-like entrance
        gsap.fromTo(resultCard, 
            { opacity: 0, y: 40, scale: 0.98 },
            { opacity: 1, y: 0, scale: 1, duration: 0.8, ease: "expo.out" }
        );

        // Animated Counter
        const safeFare = Math.max(0, data.predicted_fare);
        const fareEl = document.getElementById('predictedFare');
        
        const countObj = { val: 0 };
        gsap.to(countObj, {
            val: safeFare,
            duration: 2,
            ease: "power4.out",
            onUpdate: () => {
                fareEl.textContent = countObj.val.toLocaleString('en-IN', { 
                    minimumFractionDigits: 2, 
                    maximumFractionDigits: 2 
                });
            }
        });

        // Update Breakdown Table
        const base = 40.00;
        const total = safeFare;
        const distPart = Math.max(0, total - base);

        document.getElementById('base_fare_display').textContent = `₹${base.toFixed(2)}`;
        document.getElementById('distance_pricing_display').textContent = `₹${distPart.toFixed(2)}`;
        document.getElementById('surge_display').textContent = `${Math.max(0, inputs.surge).toFixed(1)}x`;
        document.getElementById('total_fare_display').textContent = `₹${total.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
        
        // Final polish: animate table rows
        gsap.from(".breakdown-table .row", {
            opacity: 0,
            x: -10,
            stagger: 0.1,
            duration: 0.5,
            ease: "power2.out",
            delay: 0.3
        });

        // Render SHAP explanation if available
        if (data.shap_explanation) {
            console.log("SHAP Explanation received:", data.shap_explanation);
            renderShapWaterfall(data.shap_explanation);
        } else {
            console.warn("No SHAP explanation data in response.");
        }
    };

    const notify = (msg, type) => {
        const toast = document.createElement('div');
        toast.style.cssText = `
            position: fixed; bottom: 2.5rem; left: 50%; transform: translateX(-50%);
            background: ${type === 'error' ? '#E11900' : '#05A357'};
            color: white; padding: 0.875rem 2rem; border-radius: 12px; font-weight: 600;
            font-size: 0.875rem; z-index: 9999; box-shadow: 0 12px 30px rgba(0,0,0,0.5);
        `;
        toast.textContent = msg;
        document.body.appendChild(toast);
        
        gsap.from(toast, { y: 20, opacity: 0, duration: 0.4 });
        setTimeout(() => {
            gsap.to(toast, { y: 20, opacity: 0, duration: 0.4, onComplete: () => toast.remove() });
        }, 3000);
    };

    // --- SHAP Waterfall Renderer ---
    const renderShapWaterfall = (shapData) => {
        const container = document.getElementById('shapWaterfall');
        const section = document.getElementById('shapSection');
        container.innerHTML = '';

        const features = shapData.features || [];
        if (features.length === 0) return;

        // Show the section
        section.classList.remove('hidden');

        // Find max absolute contribution for bar scaling
        const maxAbs = Math.max(...features.map(f => Math.abs(f.contribution)), 1);

        features.forEach((feat, idx) => {
            const row = document.createElement('div');
            row.className = 'shap-row';

            const isPositive = feat.contribution >= 0;
            const barWidth = (Math.abs(feat.contribution) / maxAbs) * 100;

            // Clean up feature name for display
            const displayName = feat.feature
                .replace(/_/g, ' ')
                .replace(/Vehicle Type /, '')
                .replace(/Payment Method /, '')
                .replace(/Booking Status /, '');

            const sign = isPositive ? '+' : '';

            row.innerHTML = `
                <div class="shap-label">${displayName}</div>
                <div class="shap-bar-track">
                    <div class="shap-bar ${isPositive ? 'shap-positive' : 'shap-negative'}" style="width: 0%"></div>
                </div>
                <div class="shap-value ${isPositive ? 'shap-positive-text' : 'shap-negative-text'}">${sign}${feat.contribution.toFixed(0)}</div>
            `;

            container.appendChild(row);

            // Animate bar width with GSAP
            const bar = row.querySelector('.shap-bar');
            gsap.to(bar, {
                width: `${barWidth}%`,
                duration: 0.8,
                delay: 0.6 + idx * 0.08,
                ease: "power3.out"
            });
        });

        // Animate the entire section entrance
        gsap.fromTo(section,
            { opacity: 0, y: 20 },
            { opacity: 1, y: 0, duration: 0.6, ease: "power2.out", delay: 0.4 }
        );

        // Re-render Lucide icons for the new brain icon
        if (window.lucide) lucide.createIcons();
    };
});
