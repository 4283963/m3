import json
import time
import sys
import logging
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("integration_test")


class IntegrationTest:
    def __init__(self):
        self.data_dir = Path("data")
        self.predictor_dir = Path("predictor/data")

    def run_full_pipeline(self):
        logger.info("=" * 60)
        logger.info("Starting Integration Test: Full Pipeline")
        logger.info("=" * 60)

        results = {}

        results["simulator"] = self._test_simulator()
        results["collector"] = self._test_collector()
        results["predictor"] = self._test_predictor()
        results["alert"] = self._test_alert()

        logger.info("=" * 60)
        logger.info("Integration Test Results:")
        for name, result in results.items():
            status = "PASS" if result["success"] else "FAIL"
            logger.info(f"  {name}: {status}")
            if not result["success"]:
                logger.info(f"    Error: {result.get('error', 'Unknown')}")
        logger.info("=" * 60)

        return all(r["success"] for r in results.values())

    def _test_simulator(self):
        logger.info("Testing IoT Simulator...")
        try:
            from scripts.iot_simulator import IoTSimulator

            sim = IoTSimulator()
            records = sim.generate_all_zones(hours=2)

            if len(records) > 0:
                filepath = sim.save_raw_data(records)
                logger.info(f"  Generated {len(records)} records")
                logger.info(f"  Saved to: {filepath}")
                return {"success": True, "records": len(records)}
            else:
                return {"success": False, "error": "No records generated"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _test_collector(self):
        logger.info("Testing Data Collector...")
        try:
            from data_collector.main import DataCollectorService

            service = DataCollectorService()

            raw_files = list(self.data_dir.glob("raw/iot_raw_*.json"))
            if not raw_files:
                return {"success": False, "error": "No raw data files found"}

            latest_raw = max(raw_files, key=lambda f: f.stat().st_mtime)
            logger.info(f"  Using raw data: {latest_raw}")

            with open(latest_raw, "r", encoding="utf-8") as f:
                raw_data = json.load(f)

            cleaned_data = service.cleaner.clean_and_denoise(raw_data)

            logger.info(f"  Raw records: {len(raw_data)}")
            logger.info(f"  Cleaned zones: {len(cleaned_data)}")
            for zone_id, records in cleaned_data.items():
                logger.info(f"    {zone_id}: {len(records)} records")

            if len(cleaned_data) > 0:
                return {"success": True, "zones": len(cleaned_data)}
            else:
                return {"success": False, "error": "No cleaned data"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _test_predictor(self):
        logger.info("Testing Predictor...")
        try:
            from predictor.main import PredictorService

            service = PredictorService()

            raw_files = list(self.data_dir.glob("raw/iot_raw_*.json"))
            if not raw_files:
                return {"success": False, "error": "No raw data files found"}

            latest_raw = max(raw_files, key=lambda f: f.stat().st_mtime)
            with open(latest_raw, "r", encoding="utf-8") as f:
                raw_data = json.load(f)

            cleaned_data = service.cleaner.clean_and_denoise(raw_data)
            predictions = service.process_data(cleaned_data)

            logger.info(f"  Predictions made for {len(predictions)} zones")
            for zone_id, pred in predictions.items():
                drift = pred.get("drift_analysis", {})
                logger.info(f"    {zone_id}: "
                          f"will_drift={drift.get('will_drift', 'N/A')}, "
                          f"severity={drift.get('severity', 'N/A')}")

            output_file = self.predictor_dir / "output.json"
            if output_file.exists():
                logger.info(f"  Output saved to: {output_file}")

            return {"success": True, "predictions": len(predictions)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _test_alert(self):
        logger.info("Testing Alert Generation...")
        try:
            alert_file = self.predictor_dir / "alerts.json"
            if alert_file.exists():
                with open(alert_file, "r", encoding="utf-8") as f:
                    alert_data = json.load(f)

                alerts = alert_data.get("alerts", [])
                logger.info(f"  Alerts generated: {len(alerts)}")
                for alert in alerts:
                    logger.info(f"    {alert['alert_id']}: "
                              f"severity={alert['severity']}, "
                              f"zone={alert['zone_name']}")

                if len(alerts) > 0:
                    return {"success": True, "alerts": len(alerts)}
                else:
                    logger.info("  No alerts generated (temperature within limits)")
                    return {"success": True, "alerts": 0}
            else:
                logger.info("  No alert file (temperature may be within limits)")
                return {"success": True, "alerts": 0}
        except Exception as e:
            return {"success": False, "error": str(e)}


def main():
    tester = IntegrationTest()
    success = tester.run_full_pipeline()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
