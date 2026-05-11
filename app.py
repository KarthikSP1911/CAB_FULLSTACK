from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import joblib
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
from fastapi.middleware.cors import CORSMiddleware
import shap
import sys

app = FastAPI(title="Cab Services Fare Predictor API")

# Enable CORS for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paths
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "Cab Services ML" / "models" / "model_pipeline1.pkl"
BACKGROUND_PATH = BASE_DIR / "Cab Services ML" / "models" / "shap_background.npz"

# Mount static files (CSS, JS)
app.mount("/frontend", StaticFiles(directory=BASE_DIR / "frontend"), name="frontend")

# --- Load model pipeline ---
model = None
try:
    model = joblib.load(MODEL_PATH)
    print(f"Model loaded from {MODEL_PATH}")
except Exception as e:
    print(f"Error loading model: {e}")

# --- Initialize SHAP explainer ---
shap_explainer = None
shap_feature_names = None

if model is not None:
    try:
        # Add project root so preprocessing module is importable
        sys.path.insert(0, str(BASE_DIR / "Cab Services ML"))
        from data_preprocessing import preprocess

        if BACKGROUND_PATH.exists():
            # Load cached background data
            bg = np.load(BACKGROUND_PATH, allow_pickle=True)
            X_bg_transformed = bg["X_bg"]
            
            # If stored as a sparse matrix object in npz, it might be wrapped in a 0-d array
            if X_bg_transformed.dtype == object and X_bg_transformed.size == 1:
                X_bg_transformed = X_bg_transformed.item()
            
            # Convert sparse to dense for SHAP explainer
            if hasattr(X_bg_transformed, "toarray"):
                X_bg_transformed = X_bg_transformed.toarray()
                
            shap_feature_names = list(bg["feature_names"])
            print(f"SHAP background loaded from cache ({X_bg_transformed.shape[0]} samples)")
        else:
            # Build background data on first run
            df = preprocess()
            FEATURE_ORDER = [
                "Ride Distance", "Customer Rating", "Driver Ratings",
                "Hour", "Time_Block", "Weekday", "Is_Weekend", "Month", "Surge",
                "Vehicle Type", "Booking Status", "Payment Method",
            ]
            X_bg = df[FEATURE_ORDER].sample(n=100, random_state=42)
            preprocessor = model.named_steps["preprocessor"]
            X_bg_transformed = preprocessor.transform(X_bg)
            
            # Ensure dense before caching and using
            if hasattr(X_bg_transformed, "toarray"):
                X_bg_transformed = X_bg_transformed.toarray()
                
            shap_feature_names = list(preprocessor.get_feature_names_out())
            # Cache for future startups
            np.savez(BACKGROUND_PATH, X_bg=X_bg_transformed, feature_names=shap_feature_names)
            print(f"SHAP background computed & cached ({X_bg_transformed.shape[0]} samples)")

        regressor = model.named_steps["regressor"]
        shap_explainer = shap.Explainer(regressor, X_bg_transformed, feature_names=shap_feature_names)
        print("SHAP explainer initialized.")
    except Exception as e:
        print(f"SHAP init warning (predictions still work): {e}")
        shap_explainer = None

class PredictionRequest(BaseModel):
    ride_distance: float
    vehicle_type: str
    booking_status: str = "Completed"
    payment_method: str
    customer_rating: int = 5
    driver_ratings: int = 5
    surge: float = 1.0
    ride_time: str = None  # Expected format "YYYY-MM-DDTHH:MM"

@app.get("/")
def read_root():
    return FileResponse(BASE_DIR / "frontend" / "index.html")

@app.post("/predict")
async def predict(data: PredictionRequest):
    if model is None:
        raise HTTPException(status_code=500, detail="Model artifact not found on server.")

    try:
        # 1. Parse Datetime features (handles both naive and timezone-aware ISO strings)
        if data.ride_time:
            # Remove timezone info if present, treat as local time
            dt_str = data.ride_time
            if '+' in dt_str or dt_str.endswith('Z'):
                # Has timezone - parse and convert to naive local time
                dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
                # Convert to local time and strip timezone
                dt = dt.astimezone().replace(tzinfo=None)
            else:
                # No timezone - treat as local time directly
                dt = datetime.fromisoformat(dt_str)
        else:
            dt = datetime.now()
        
        hour = dt.hour
        time_block = hour // 4
        weekday = dt.weekday()
        is_weekend = 1 if weekday >= 5 else 0
        month = dt.month

        # 2. Prepare DataFrame for Pipeline (must match training feature order exactly)
        input_data = {
            "Ride Distance": data.ride_distance,
            "Customer Rating": data.customer_rating,
            "Driver Ratings": data.driver_ratings,
            "Hour": hour,
            "Time_Block": time_block,
            "Weekday": weekday,
            "Is_Weekend": is_weekend,
            "Month": month,
            "Surge": data.surge,
            "Vehicle Type": data.vehicle_type,
            "Booking Status": data.booking_status,
            "Payment Method": data.payment_method
        }

        df = pd.DataFrame([input_data])
        
        # 3. Inference
        prediction = model.predict(df)

        # 4. SHAP explanation
        shap_data = None
        if shap_explainer is not None:
            try:
                preprocessor = model.named_steps["preprocessor"]
                df_transformed = preprocessor.transform(df)
                
                # CRITICAL: Ensure dense array for SHAP and indexing
                if hasattr(df_transformed, "toarray"):
                    df_transformed = df_transformed.toarray()
                
                sv = shap_explainer(df_transformed)

                # Robustly extract base value (handles scalars or arrays)
                base_val = sv.base_values
                if hasattr(base_val, "__len__") and len(base_val) > 0:
                    base_val = base_val[0]
                base_val = float(base_val)

                features_list = []
                # sv.values can be (1, N) or (N,) depending on SHAP version
                shap_values = sv.values[0] if len(sv.values.shape) > 1 else sv.values
                
                for i, fname in enumerate(shap_feature_names):
                    sv_i = float(shap_values[i])
                    if abs(sv_i) > 0.01:  # skip negligible contributions
                        # Safely get feature value from transformed array
                        feat_val = float(df_transformed[0][i])
                        features_list.append({
                            "feature": fname,
                            "value": feat_val,
                            "contribution": round(sv_i, 2),
                        })
                
                # Sort by absolute contribution (most impactful first)
                features_list.sort(key=lambda x: abs(x["contribution"]), reverse=True)

                if features_list:
                    shap_data = {
                        "base_value": round(base_val, 2),
                        "features": features_list[:10],  # top 10
                    }
            except Exception as e:
                print(f"SHAP computation error: {e}")
                import traceback
                traceback.print_exc()

        response = {
            "predicted_fare": float(round(prediction[0], 2)),
            "currency": "INR",
            "features_derived": {
                "hour": hour,
                "is_weekend": bool(is_weekend)
            }
        }
        if shap_data is not None:
            response["shap_explanation"] = shap_data

        return response
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
