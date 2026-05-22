import json
import time
import logging
import sys
import os
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from data_collector.config import ConfigLoader
from data_collector.collector import IoTDataCollector
from data_collector.cleaner import DataCleaner
from data_collector.timestamp_utils import format_iso_timestamp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("data_collector")


class DataCollectorService:
    def __init__(self, config_path="config/config.yaml"):
        self.config_loader = ConfigLoader(config_path)
        self.config = self.config_loader.config
        self.zones = self.config_loader.zones

        self.collector = IoTDataCollector(self.config)
        self.cleaner = DataCleaner(self.zones)

        self.pull_interval = self.config.get("data_collector", {}).get("pull_interval_seconds", 60)
        self.batch_size = self.config.get("data_collector", {}).get("batch_size", 100)
        self.output_dir = Path(self.config.get("data_collector", {}).get("output_dir", "data/cleaned"))
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.zone_ids = [z["zone_id"] for z in self.zones]
        self._running = False

    def run_once(self):
        logger.info("Starting data collection cycle...")
        try:
            raw_data = self.collector.fetch_temperature_data(
                zone_ids=self.zone_ids,
                batch_size=self.batch_size
            )
            if not raw_data:
                logger.warning("No data fetched from IoT platform")
                return {}

            cleaned_data = self.cleaner.clean_and_denoise(raw_data)
            self._save_cleaned_data(cleaned_data)
            self._publish_to_predictor(cleaned_data)

            logger.info(f"Data collection cycle completed. Zones processed: {len(cleaned_data)}")
            return cleaned_data
        except Exception as e:
            logger.error(f"Error in data collection cycle: {e}", exc_info=True)
            return {}

    def _save_cleaned_data(self, cleaned_data: dict):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        for zone_id, records in cleaned_data.items():
            filepath = self.output_dir / f"{zone_id}_{timestamp}.json"
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
            logger.debug(f"Saved {len(records)} records to {filepath}")

    def _publish_to_predictor(self, cleaned_data: dict):
        payload = {
            "timestamp": format_iso_timestamp(),
            "source": "data_collector",
            "data": cleaned_data
        }
        predictor_input = Path("predictor/data/input.json")
        predictor_input.parent.mkdir(parents=True, exist_ok=True)
        with open(predictor_input, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        logger.debug(f"Published cleaned data to predictor input")

    def run_loop(self):
        self._running = True
        logger.info(f"Data Collector Service started. Pull interval: {self.pull_interval}s")
        logger.info(f"Monitoring zones: {self.zone_ids}")

        while self._running:
            try:
                self.run_once()
            except KeyboardInterrupt:
                logger.info("Received shutdown signal")
                break
            except Exception as e:
                logger.error(f"Unexpected error in run loop: {e}", exc_info=True)
            time.sleep(self.pull_interval)

        logger.info("Data Collector Service stopped")

    def stop(self):
        self._running = False


def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config/config.yaml"
    service = DataCollectorService(config_path)

    if "--once" in sys.argv:
        service.run_once()
    else:
        try:
            service.run_loop()
        except KeyboardInterrupt:
            service.stop()


if __name__ == "__main__":
    main()
