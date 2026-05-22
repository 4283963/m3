import json
import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.preprocessing import MinMaxScaler

logger = logging.getLogger(__name__)


def format_iso_timestamp(dt: Optional[datetime] = None) -> str:
    if dt is None:
        dt = datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


class TemperaturePredictor:
    def __init__(self, config: Dict, zones_config: List[Dict]):
        predictor_cfg = config.get("predictor", {})
        self.model_path = predictor_cfg.get("model_path", "predictor/model/lstm_model.h5")
        self.scaler_path = predictor_cfg.get("scaler_path", "predictor/model/scaler.pkl")
        self.lookback_minutes = predictor_cfg.get("lookback_window_minutes", 60)
        self.prediction_horizon_minutes = predictor_cfg.get("prediction_horizon_minutes", 15)
        self.sampling_interval = predictor_cfg.get("sampling_interval_seconds", 60)
        self.drift_threshold_high = predictor_cfg.get("drift_threshold_high", 0.85)
        self.drift_threshold_medium = predictor_cfg.get("drift_threshold_medium", 0.70)

        self.zones = {z["zone_id"]: z for z in zones_config}
        self.model = None
        self.scaler = None
        self._load_model()

    def _load_model(self):
        try:
            import tensorflow as tf
            model_file = Path(self.model_path)
            if model_file.exists():
                self.model = tf.keras.models.load_model(self.model_path)
                logger.info(f"Loaded LSTM model from {self.model_path}")
            else:
                logger.warning(f"Model file not found at {self.model_path}, creating lightweight model")
                self.model = self._create_lightweight_model(num_features=2)
        except ImportError:
            logger.warning("TensorFlow not available, using fallback prediction")
            self.model = None

        try:
            import pickle
            scaler_file = Path(self.scaler_path)
            if scaler_file.exists():
                with open(scaler_file, "rb") as f:
                    self.scaler = pickle.load(f)
                logger.info(f"Loaded scaler from {self.scaler_path}")
            else:
                self.scaler = MinMaxScaler(feature_range=(0, 1))
                logger.info("Created new MinMaxScaler")
        except Exception as e:
            logger.warning(f"Failed to load scaler: {e}")
            self.scaler = MinMaxScaler(feature_range=(0, 1))

    def _create_lightweight_model(self, num_features: int = 2):
        try:
            import tensorflow as tf
            from tensorflow.keras.models import Sequential
            from tensorflow.keras.layers import LSTM, Dense, Dropout

            lookback_steps = self.lookback_minutes * 60 // self.sampling_interval

            model = Sequential([
                LSTM(64, input_shape=(lookback_steps, num_features), return_sequences=False),
                Dropout(0.2),
                Dense(32, activation="relu"),
                Dense(self.prediction_horizon_minutes * 60 // self.sampling_interval, activation="linear")
            ])
            model.compile(optimizer="adam", loss="mse", metrics=["mae"])
            logger.info("Created lightweight LSTM model with multi-feature support")
            return model
        except ImportError:
            return None

    def predict_drift(self, zone_id: str, temperature_series: np.ndarray,
                      timestamps: np.ndarray,
                      adjacent_zone_data: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]] = None) -> Dict:
        zone = self.zones.get(zone_id)
        if not zone:
            return {"zone_id": zone_id, "error": "Unknown zone"}

        if len(temperature_series) < 10:
            return {
                "zone_id": zone_id,
                "prediction_available": False,
                "reason": "Insufficient historical data",
                "data_points": len(temperature_series)
            }

        predictions = self._forecast_with_adjacent(
            temperature_series, adjacent_zone_data
        )
        if predictions is None:
            return {
                "zone_id": zone_id,
                "prediction_available": False,
                "reason": "Prediction model not available",
                "data_points": len(temperature_series)
            }

        adjacent_analysis = self._analyze_adjacent_zones(
            zone, temperature_series, adjacent_zone_data
        )
        drift_analysis = self._analyze_drift(
            zone, predictions, temperature_series, adjacent_analysis
        )

        return {
            "zone_id": zone_id,
            "zone_name": zone.get("zone_name", ""),
            "truck_id": zone.get("truck_id", ""),
            "prediction_available": True,
            "prediction_horizon_minutes": self.prediction_horizon_minutes,
            "lookback_window_minutes": self.lookback_minutes,
            "current_temp": float(temperature_series[-1]) if len(temperature_series) > 0 else None,
            "predicted_temps": [float(p) for p in predictions],
            "drift_analysis": drift_analysis,
            "adjacent_analysis": adjacent_analysis,
            "threshold": {
                "lower": zone.get("temperature_lower"),
                "upper": zone.get("temperature_upper"),
                "warning_lower": zone.get("warning_lower"),
                "warning_upper": zone.get("warning_upper")
            },
            "timestamp": format_iso_timestamp()
        }

    def _forecast_with_adjacent(
        self, temperature_series: np.ndarray,
        adjacent_zone_data: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]]
    ) -> Optional[np.ndarray]:
        if self.model is None:
            return self._fallback_forecast(temperature_series)

        try:
            lookback_steps = self.lookback_minutes * 60 // self.sampling_interval
            if len(temperature_series) < lookback_steps:
                lookback_steps = len(temperature_series)

            recent_data = temperature_series[-lookback_steps:]

            features = self._build_features(recent_data, adjacent_zone_data, lookback_steps)

            if not hasattr(self.scaler, "scale_") or self.scaler.scale_ is None:
                self.scaler.fit(features)

            scaled_data = self.scaler.transform(features)
            input_seq = scaled_data.reshape(1, lookback_steps, -1)

            scaled_pred = self.model.predict(input_seq, verbose=0)[0]
            predictions = self.scaler.inverse_transform(
                scaled_pred.reshape(-1, 1)
            ).flatten()

            return predictions
        except Exception as e:
            logger.error(f"Model prediction with adjacent zones failed: {e}")
            return self._fallback_forecast(temperature_series)

    def _build_features(
        self, temperature_series: np.ndarray,
        adjacent_zone_data: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]],
        lookback_steps: int
    ) -> np.ndarray:
        features = temperature_series.reshape(-1, 1)

        if adjacent_zone_data:
            for adj_zone_id, (adj_temps, adj_ts) in adjacent_zone_data.items():
                if len(adj_temps) >= lookback_steps:
                    adj_recent = adj_temps[-lookback_steps:]
                    temp_diff = temperature_series - adj_recent
                    features = np.column_stack([features, temp_diff.reshape(-1, 1)])
                else:
                    temp_diff = np.zeros(lookback_steps)
                    features = np.column_stack([features, temp_diff.reshape(-1, 1)])

        if features.shape[1] == 1:
            temp_diff_zeros = np.zeros(lookback_steps)
            features = np.column_stack([features, temp_diff_zeros.reshape(-1, 1)])

        return features

    def _analyze_adjacent_zones(
        self, zone: Dict, temperature_series: np.ndarray,
        adjacent_zone_data: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]]
    ) -> Dict:
        if not adjacent_zone_data:
            return {"has_adjacent_data": False, "adjacent_zones": [], "heat_leakage_detected": False}

        adjacent_zones = zone.get("adjacent_zones", [])
        current_temp = float(temperature_series[-1]) if len(temperature_series) > 0 else 0

        adjacent_info = []
        heat_leakage_detected = False
        problematic_adjacent = []

        for adj_zone_id in adjacent_zones:
            if adj_zone_id in adjacent_zone_data:
                adj_temps, adj_ts = adjacent_zone_data[adj_zone_id]
                if len(adj_temps) > 0:
                    adj_temp = float(adj_temps[-1])
                    temp_diff = current_temp - adj_temp

                    adj_zone_config = self.zones.get(adj_zone_id, {})
                    adj_name = adj_zone_config.get("zone_name", adj_zone_id)

                    is_leakage = self._detect_heat_leakage(
                        zone, adj_zone_config, temperature_series, adj_temps
                    )

                    if is_leakage:
                        heat_leakage_detected = True
                        problematic_adjacent.append(adj_zone_id)

                    adjacent_info.append({
                        "zone_id": adj_zone_id,
                        "zone_name": adj_name,
                        "current_temp": adj_temp,
                        "temp_diff": temp_diff,
                        "heat_leakage_detected": is_leakage
                    })

        return {
            "has_adjacent_data": True,
            "adjacent_zones": adjacent_info,
            "heat_leakage_detected": heat_leakage_detected,
            "problematic_adjacent_zones": problematic_adjacent
        }

    def _detect_heat_leakage(
        self, zone_config: Dict, adj_zone_config: Dict,
        zone_temps: np.ndarray, adj_temps: np.ndarray
    ) -> bool:
        if len(zone_temps) < 5 or len(adj_temps) < 5:
            return False

        zone_trend = float(zone_temps[-1] - zone_temps[0]) / len(zone_temps)
        adj_temp = float(adj_temps[-1])
        zone_temp = float(zone_temps[-1])

        zone_upper = zone_config.get("temperature_upper", float("inf"))
        zone_lower = zone_config.get("temperature_lower", float("-inf"))

        adj_upper = adj_zone_config.get("temperature_upper", float("inf"))
        adj_lower = adj_zone_config.get("temperature_lower", float("-inf"))

        if adj_temp > zone_upper and zone_trend > 0:
            if adj_zone_config.get("temperature_upper", 0) > zone_config.get("temperature_upper", 0):
                return True

        if adj_temp < zone_lower and zone_trend < 0:
            if adj_zone_config.get("temperature_lower", 100) < zone_config.get("temperature_lower", 100):
                return True

        temp_diff = abs(zone_temp - adj_temp)
        if temp_diff > 10 and abs(zone_trend) > 0.1:
            return True

        return False

    def _forecast(self, temperature_series: np.ndarray) -> Optional[np.ndarray]:
        return self._forecast_with_adjacent(temperature_series, None)

    def _fallback_forecast(self, temperature_series: np.ndarray) -> np.ndarray:
        n = len(temperature_series)
        if n < 3:
            return np.full(self.prediction_horizon_minutes, temperature_series[-1])

        recent = temperature_series[-min(n, 30):]
        x = np.arange(len(recent))
        slope, intercept = np.polyfit(x, recent, 1)

        future_steps = self.prediction_horizon_minutes * 60 // self.sampling_interval
        future_x = np.arange(len(recent), len(recent) + future_steps)
        predictions = slope * future_x + intercept

        noise = np.random.normal(0, np.std(recent) * 0.1, future_steps)
        predictions += noise

        return predictions

    def _analyze_drift(self, zone: Dict, predictions: np.ndarray,
                       historical: np.ndarray,
                       adjacent_analysis: Optional[Dict] = None) -> Dict:
        upper = zone.get("temperature_upper", float("inf"))
        lower = zone.get("temperature_lower", float("-inf"))
        warning_upper = zone.get("warning_upper", upper)
        warning_lower = zone.get("warning_lower", lower)

        max_pred = np.max(predictions)
        min_pred = np.min(predictions)
        mean_pred = np.mean(predictions)

        will_exceed_upper = max_pred > upper
        will_exceed_lower = min_pred < lower
        will_warn_upper = max_pred > warning_upper
        will_warn_lower = min_pred < warning_lower

        if will_exceed_upper or will_exceed_lower:
            severity = "HIGH"
        elif will_warn_upper or will_warn_lower:
            severity = "MEDIUM"
        else:
            severity = "LOW"

        if len(historical) > 1:
            trend = float(historical[-1] - historical[0]) / len(historical)
        else:
            trend = 0.0

        upper_violation_prob = float(np.mean(predictions > upper)) if len(predictions) > 0 else 0.0
        lower_violation_prob = float(np.mean(predictions < lower)) if len(predictions) > 0 else 0.0
        drift_probability = max(upper_violation_prob, lower_violation_prob)

        heat_leakage_detected = (
            adjacent_analysis is not None
            and adjacent_analysis.get("heat_leakage_detected", False)
        )

        if heat_leakage_detected and severity != "HIGH":
            severity = "MEDIUM" if severity == "LOW" else severity

        will_drift = (
            drift_probability >= self.drift_threshold_high or
            (drift_probability >= self.drift_threshold_medium and severity != "LOW")
        )

        return {
            "will_drift": will_drift,
            "severity": severity,
            "trend_per_sample": trend,
            "predicted_max": float(max_pred),
            "predicted_min": float(min_pred),
            "predicted_mean": float(mean_pred),
            "upper_violation_probability": upper_violation_prob,
            "lower_violation_probability": lower_violation_prob,
            "will_exceed_upper": will_exceed_upper,
            "will_exceed_lower": will_exceed_lower,
            "will_warn_upper": will_warn_upper,
            "will_warn_lower": will_warn_lower,
            "heat_leakage_detected": heat_leakage_detected,
            "exceed_time_index": self._find_exceed_time(predictions, upper, lower)
        }

    def _find_exceed_time(self, predictions: np.ndarray, upper: float, lower: float) -> Optional[int]:
        for i, pred in enumerate(predictions):
            if pred > upper or pred < lower:
                return i + 1
        return None
