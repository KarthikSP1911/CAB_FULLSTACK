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

app = FastAPI(title="Cab Services Fare Predictor API")

# Enable CORS for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load the model pipeline
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "Cab Services ML" / "models" / "model_pipeline1.pkl"

# Mount static files (CSS, JS)
app.mount("/frontend", StaticFiles(directory=BASE_DIR / "frontend"), name="frontend")

try:
    model = joblib.load(MODEL_PATH)
    print(f"Model loaded from {MODEL_PATH}")
except Exception as e:
    print(f"Error loading model: {e}")
    model = None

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
        # 1. Parse Datetime features
        dt = datetime.fromisoformat(data.ride_time) if data.ride_time else datetime.now()
        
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
        
        return {
            "predicted_fare": float(round(prediction[0], 2)),
            "currency": "INR",
            "features_derived": {
                "hour": hour,
                "is_weekend": bool(is_weekend)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
