import numpy as np
import json
import pickle
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Tuple, List

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("train_lstm")


class LSTMTrainer:
    def __init__(self, lookback_minutes: int = 60, prediction_minutes: int = 15,
                 sampling_interval: int = 60):
        self.lookback_minutes = lookback_minutes
        self.prediction_minutes = prediction_minutes
        self.sampling_interval = sampling_interval

        self.lookback_steps = lookback_minutes * 60 // sampling_interval
        self.prediction_steps = prediction_minutes * 60 // sampling_interval

        self.model = None
        self.scaler = None

    def generate_training_data(self, num_samples: int = 1000,
                                zone_temps: Tuple[float, float] = (2.0, 8.0)) -> Tuple[np.ndarray, np.ndarray]:
        logger.info(f"Generating {num_samples} training samples...")

        X, y = [], []
        lower, upper = zone_temps
        center = (lower + upper) / 2
        amplitude = (upper - lower) / 2

        for _ in range(num_samples):
            base_temps = np.random.normal(center, amplitude * 0.3, self.lookback_steps)

            drift_type = np.random.choice(["stable", "rising", "falling", "oscillating"])

            if drift_type == "rising":
                trend = np.linspace(0, amplitude * 1.5, self.lookback_steps)
                base_temps += trend
            elif drift_type == "falling":
                trend = np.linspace(0, -amplitude * 1.5, self.lookback_steps)
                base_temps += trend
            elif drift_type == "oscillating":
                t = np.linspace(0, 4 * np.pi, self.lookback_steps)
                base_temps += np.sin(t) * amplitude * 0.5

            noise = np.random.normal(0, amplitude * 0.1, self.lookback_steps)
            temps = base_temps + noise

            X.append(temps.reshape(-1, 1))

            future_temps = temps[-1] + np.cumsum(np.random.normal(0, amplitude * 0.1, self.prediction_steps))
            if drift_type == "rising":
                future_temps += np.linspace(0, amplitude * 0.5, self.prediction_steps)
            elif drift_type == "falling":
                future_temps -= np.linspace(0, amplitude * 0.5, self.prediction_steps)

            y.append(future_temps)

        X = np.array(X)
        y = np.array(y)

        logger.info(f"Training data shape: X={X.shape}, y={y.shape}")
        return X, y

    def scale_data(self, X: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        from sklearn.preprocessing import MinMaxScaler

        self.scaler = MinMaxScaler(feature_range=(0, 1))

        X_flat = X.reshape(-1, 1)
        self.scaler.fit(X_flat)

        X_scaled = np.array([self.scaler.transform(x) for x in X])
        y_scaled = np.array([self.scaler.transform(y_i.reshape(-1, 1)).flatten() for y_i in y])

        logger.info("Data scaled successfully")
        return X_scaled, y_scaled

    def build_model(self):
        try:
            from tensorflow.keras.models import Sequential
            from tensorflow.keras.layers import LSTM, Dense, Dropout

            model = Sequential([
                LSTM(128, input_shape=(self.lookback_steps, 1), return_sequences=True),
                Dropout(0.2),
                LSTM(64, return_sequences=False),
                Dropout(0.2),
                Dense(32, activation="relu"),
                Dense(self.prediction_steps, activation="linear")
            ])

            model.compile(
                optimizer="adam",
                loss="mse",
                metrics=["mae"]
            )

            self.model = model
            logger.info(f"Model built: {model.summary()}")
            return model
        except ImportError:
            logger.error("TensorFlow not installed. Cannot build model.")
            return None

    def train(self, X: np.ndarray, y: np.ndarray, epochs: int = 50,
              batch_size: int = 32, validation_split: float = 0.2):
        if self.model is None:
            logger.error("Model not built. Call build_model first.")
            return None

        X_scaled, y_scaled = self.scale_data(X, y)

        logger.info(f"Training model for {epochs} epochs...")

        history = self.model.fit(
            X_scaled, y_scaled,
            epochs=epochs,
            batch_size=batch_size,
            validation_split=validation_split,
            verbose=1
        )

        logger.info(f"Training completed. Final loss: {history.history['loss'][-1]:.4f}")
        return history

    def save_model(self, model_path: str = "predictor/model/lstm_model.h5",
                   scaler_path: str = "predictor/model/scaler.pkl"):
        model_dir = Path(model_path).parent
        model_dir.mkdir(parents=True, exist_ok=True)

        if self.model:
            self.model.save(model_path)
            logger.info(f"Model saved to {model_path}")

        if self.scaler:
            with open(scaler_path, "wb") as f:
                pickle.dump(self.scaler, f)
            logger.info(f"Scaler saved to {scaler_path}")

    def load_model(self, model_path: str = "predictor/model/lstm_model.h5",
                   scaler_path: str = "predictor/model/scaler.pkl"):
        try:
            from tensorflow.keras.models import load_model

            if Path(model_path).exists():
                self.model = load_model(model_path)
                logger.info(f"Model loaded from {model_path}")

            if Path(scaler_path).exists():
                with open(scaler_path, "rb") as f:
                    self.scaler = pickle.load(f)
                logger.info(f"Scaler loaded from {scaler_path}")
        except ImportError:
            logger.error("TensorFlow not installed.")

    def predict(self, temperature_series: np.ndarray) -> np.ndarray:
        if self.model is None or self.scaler is None:
            logger.error("Model or scaler not loaded")
            return np.array([])

        recent_data = temperature_series[-self.lookback_steps:]
        scaled_data = self.scaler.transform(recent_data.reshape(-1, 1))
        input_seq = scaled_data.reshape(1, self.lookback_steps, 1)

        scaled_pred = self.model.predict(input_seq, verbose=0)[0]
        predictions = self.scaler.inverse_transform(scaled_pred.reshape(-1, 1)).flatten()

        return predictions


def main():
    trainer = LSTMTrainer(
        lookback_minutes=60,
        prediction_minutes=15,
        sampling_interval=60
    )

    X, y = trainer.generate_training_data(
        num_samples=2000,
        zone_temps=(2.0, 8.0)
    )

    trainer.build_model()

    trainer.train(
        X, y,
        epochs=100,
        batch_size=64,
        validation_split=0.2
    )

    trainer.save_model(
        model_path="predictor/model/lstm_model.h5",
        scaler_path="predictor/model/scaler.pkl"
    )

    test_data = np.random.normal(5.0, 1.0, trainer.lookback_steps)
    predictions = trainer.predict(test_data)
    logger.info(f"Test predictions: {predictions}")


if __name__ == "__main__":
    main()
