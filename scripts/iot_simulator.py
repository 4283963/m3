import json
import time
import random
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("iot_simulator")


class IoTSimulator:
    def __init__(self, zones_config_path="config/zones.json"):
        with open(zones_config_path, "r", encoding="utf-8") as f:
            self.zones = json.load(f)

        self.output_dir = Path("data/raw")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_temperature_data(self, zone: Dict, hours: int = 2,
                                   interval_seconds: int = 60) -> List[Dict]:
        records = []
        now = datetime.now()
        start_time = now - timedelta(hours=hours)
        num_points = hours * 3600 // interval_seconds

        lower = zone["temperature_lower"]
        upper = zone["temperature_upper"]
        center = (lower + upper) / 2
        amplitude = (upper - lower) / 2

        base_trend = random.uniform(-0.01, 0.01)
        drift_start = random.uniform(0.6, 0.9)

        for i in range(num_points):
            timestamp = start_time + timedelta(seconds=i * interval_seconds)

            progress = i / num_points
            noise = random.gauss(0, amplitude * 0.05)

            if progress < drift_start:
                temperature = center + noise
            else:
                drift_factor = (progress - drift_start) / (1 - drift_start)
                drift_direction = random.choice([-1, 1])
                temperature = center + drift_direction * amplitude * 1.2 * drift_factor + noise

            if random.random() < 0.02:
                temperature += random.choice([-5, 5])

            if random.random() < 0.01:
                temperature = random.uniform(-100, 100)

            records.append({
                "zone_id": zone["zone_id"],
                "truck_id": zone["truck_id"],
                "timestamp": timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "temperature": round(temperature, 2),
                "humidity": round(random.uniform(30, 80), 1),
                "device_id": f"DEV-{zone['zone_id']}"
            })

        return records

    def generate_all_zones(self, hours: int = 2) -> List[Dict]:
        all_records = []
        for zone in self.zones:
            records = self.generate_temperature_data(zone, hours=hours)
            all_records.extend(records)
            logger.info(f"Generated {len(records)} records for {zone['zone_id']} ({zone['zone_name']})")
        return all_records

    def save_raw_data(self, records: List[Dict]):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = self.output_dir / f"iot_raw_{timestamp}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        logger.info(f"Saved {len(records)} raw records to {filepath}")
        return filepath

    def run_continuous(self, interval_seconds: int = 60):
        logger.info("Starting continuous IoT data simulation...")
        while True:
            try:
                records = self.generate_all_zones(hours=2)
                self.save_raw_data(records)
                logger.info(f"Sleeping for {interval_seconds}s...")
                time.sleep(interval_seconds)
            except KeyboardInterrupt:
                logger.info("Simulation stopped")
                break


def main():
    sim = IoTSimulator()
    import sys
    if "--once" in sys.argv:
        records = sim.generate_all_zones(hours=2)
        sim.save_raw_data(records)
    else:
        sim.run_continuous()


if __name__ == "__main__":
    main()
