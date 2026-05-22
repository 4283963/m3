import json
import time
import logging
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from data_collector.config import ConfigLoader
from data_collector.cleaner import DataCleaner
from data_collector.timestamp_utils import format_iso_timestamp
from predictor.predictor import TemperaturePredictor


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.bool_):
            return bool(obj)
        return super().default(obj)


def convert_numpy(obj):
    if isinstance(obj, dict):
        return {k: convert_numpy(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [convert_numpy(item) for item in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("predictor_service")


class PredictorService:
    def __init__(self, config_path="config/config.yaml"):
        self.config_loader = ConfigLoader(config_path)
        self.config = self.config_loader.config
        self.zones = self.config_loader.zones

        predictor_cfg = self.config.get("predictor", {})
        self.lookback_minutes = predictor_cfg.get("lookback_window_minutes", 60)
        self.sampling_interval = predictor_cfg.get("sampling_interval_seconds", 60)

        self.cleaner = DataCleaner(self.zones)
        self.predictor = TemperaturePredictor(self.config, self.zones)

        self.zones_dict = {z["zone_id"]: z for z in self.zones}

        self.input_file = Path("predictor/data/input.json")
        self.output_file = Path("predictor/data/output.json")
        self.alert_file = Path("predictor/data/alerts.json")
        self.input_file.parent.mkdir(parents=True, exist_ok=True)
        self.output_file.parent.mkdir(parents=True, exist_ok=True)

        self._last_modified = 0
        self._running = False

    def process_data(self, cleaned_data: Dict) -> Dict:
        results = {}
        alerts = []

        for zone_id in self.zones_dict.keys():
            zone_config = self.config_loader.get_zone(zone_id)
            if not zone_config:
                continue

            records = cleaned_data.get(zone_id, [])
            if not records:
                logger.debug(f"No data for zone {zone_id}")
                continue

            temps, timestamps = self.cleaner.extract_time_series(
                cleaned_data, zone_id,
                lookback_minutes=self.lookback_minutes,
                sampling_interval=self.sampling_interval
            )

            if len(temps) < 10:
                logger.debug(f"Insufficient data for zone {zone_id}: {len(temps)} points")
                continue

            adjacent_zone_data = self._extract_adjacent_zone_data(
                zone_config, cleaned_data
            )

            prediction = self.predictor.predict_drift(
                zone_id, temps, timestamps, adjacent_zone_data
            )
            results[zone_id] = prediction

            if prediction.get("prediction_available") and prediction.get("drift_analysis", {}).get("will_drift"):
                alert = self._build_alert(zone_id, prediction, zone_config)
                alerts.append(alert)
                logger.warning(
                    f"ALERT: Zone {zone_id} ({zone_config['zone_name']}) "
                    f"predicted to drift! Severity: {prediction['drift_analysis']['severity']}"
                )

        self._save_results(results)
        if alerts:
            self._save_alerts(alerts)
            self._notify_alert_center(alerts)

        return results

    def _extract_adjacent_zone_data(self, zone_config: Dict, cleaned_data: Dict) -> Dict:
        adjacent_zones = zone_config.get("adjacent_zones", [])
        adjacent_data = {}

        for adj_zone_id in adjacent_zones:
            adj_records = cleaned_data.get(adj_zone_id, [])
            if adj_records:
                adj_temps, adj_timestamps = self.cleaner.extract_time_series(
                    cleaned_data, adj_zone_id,
                    lookback_minutes=self.lookback_minutes,
                    sampling_interval=self.sampling_interval
                )
                if len(adj_temps) >= 10:
                    adjacent_data[adj_zone_id] = (adj_temps, adj_timestamps)

        return adjacent_data if adjacent_data else None

    def _build_alert(self, zone_id: str, prediction: Dict, zone_config: Dict) -> Dict:
        drift = prediction.get("drift_analysis", {})
        adjacent_analysis = prediction.get("adjacent_analysis", {})
        heat_leakage_detected = drift.get("heat_leakage_detected", False)

        return {
            "alert_id": f"ALT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{zone_id}",
            "zone_id": zone_id,
            "zone_name": zone_config.get("zone_name", ""),
            "truck_id": zone_config.get("truck_id", ""),
            "severity": drift.get("severity", "LOW"),
            "alert_type": "TEMPERATURE_DRIFT_PREDICTED",
            "message": self._build_alert_message(prediction, zone_config),
            "current_temperature": prediction.get("current_temp"),
            "predicted_temperature_range": {
                "min": drift.get("predicted_min"),
                "max": drift.get("predicted_max"),
                "mean": drift.get("predicted_mean")
            },
            "threshold": prediction.get("threshold", {}),
            "prediction_horizon_minutes": prediction.get("prediction_horizon_minutes"),
            "expected_exceed_time_index": drift.get("exceed_time_index"),
            "heat_leakage_detected": heat_leakage_detected,
            "adjacent_zone_analysis": adjacent_analysis,
            "timestamp": format_iso_timestamp(),
            "recipients": {
                "driver": {
                    "id": zone_config.get("driver_id", ""),
                    "name": zone_config.get("driver_name", ""),
                    "phone": zone_config.get("driver_phone", "")
                },
                "dispatcher": {
                    "id": zone_config.get("dispatcher_id", ""),
                    "name": zone_config.get("dispatcher_name", ""),
                    "phone": zone_config.get("dispatcher_phone", "")
                }
            }
        }

    def _build_alert_message(self, prediction: Dict, zone_config: Dict) -> str:
        drift = prediction.get("drift_analysis", {})
        adjacent_analysis = prediction.get("adjacent_analysis", {})
        zone_name = zone_config.get("zone_name", zone_config.get("zone_id", ""))
        truck_id = zone_config.get("truck_id", "")
        severity = drift.get("severity", "LOW")
        current = prediction.get("current_temp", "N/A")
        pred_max = drift.get("predicted_max", "N/A")
        pred_min = drift.get("predicted_min", "N/A")

        message = (
            f"[{severity}] 温度漂移预警 | 车辆: {truck_id} | "
            f"区域: {zone_name} | 当前温度: {current}°C | "
            f"预测区间: {pred_min}°C ~ {pred_max}°C | "
            f"预测窗口: {self.predictor.prediction_horizon_minutes}分钟"
        )

        if adjacent_analysis.get("heat_leakage_detected", False):
            problematic_zones = adjacent_analysis.get("problematic_adjacent_zones", [])
            if problematic_zones:
                zone_names = []
                for zid in problematic_zones:
                    zconfig = self.config_loader.get_zone(zid)
                    if zconfig:
                        zone_names.append(zconfig.get("zone_name", zid))
                    else:
                        zone_names.append(zid)
                message += f" | 疑似受相邻温区({', '.join(zone_names)})漏热影响"

        return message

    def _save_results(self, results: Dict):
        with open(self.output_file, "w", encoding="utf-8") as f:
            json.dump({
                "timestamp": format_iso_timestamp(),
                "results": convert_numpy(results)
            }, f, ensure_ascii=False, indent=2)

    def _save_alerts(self, alerts: list):
        with open(self.alert_file, "w", encoding="utf-8") as f:
            json.dump({
                "timestamp": format_iso_timestamp(),
                "alerts": convert_numpy(alerts)
            }, f, ensure_ascii=False, indent=2)

    def _notify_alert_center(self, alerts: list):
        import requests
        alert_center_url = "http://localhost:8080/api/alerts/batch"
        try:
            resp = requests.post(
                alert_center_url,
                json={"alerts": alerts},
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            if resp.status_code == 200:
                logger.info(f"Successfully sent {len(alerts)} alerts to alert center")
            else:
                logger.error(f"Failed to send alerts: HTTP {resp.status_code}")
        except requests.RequestException as e:
            logger.error(f"Failed to connect to alert center: {e}")

    def run_once(self):
        logger.info("Starting prediction cycle...")
        try:
            if not self.input_file.exists():
                logger.warning("No input data file found")
                return {}

            mtime = self.input_file.stat().st_mtime
            if mtime == self._last_modified:
                logger.debug("Input file unchanged, skipping")
                return {}
            self._last_modified = mtime

            with open(self.input_file, "r", encoding="utf-8") as f:
                payload = json.load(f)

            cleaned_data = payload.get("data", {})
            if not cleaned_data:
                logger.warning("No cleaned data in input")
                return {}

            results = self.process_data(cleaned_data)
            logger.info(f"Prediction cycle completed. Zones processed: {len(results)}")
            return results
        except Exception as e:
            logger.error(f"Error in prediction cycle: {e}", exc_info=True)
            return {}

    def run_loop(self, check_interval: int = 30):
        self._running = True
        logger.info(f"Predictor Service started. Check interval: {check_interval}s")

        while self._running:
            try:
                self.run_once()
            except KeyboardInterrupt:
                logger.info("Received shutdown signal")
                break
            except Exception as e:
                logger.error(f"Unexpected error: {e}", exc_info=True)
            time.sleep(check_interval)

        logger.info("Predictor Service stopped")

    def stop(self):
        self._running = False


def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config/config.yaml"
    service = PredictorService(config_path)

    if "--once" in sys.argv:
        service.run_once()
    else:
        try:
            service.run_loop()
        except KeyboardInterrupt:
            service.stop()


if __name__ == "__main__":
    main()
