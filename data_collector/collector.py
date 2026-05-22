import requests
import time
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class IoTDataCollector:
    def __init__(self, config: Dict):
        collector_cfg = config.get("data_collector", {}).get("iot_platform", {})
        self.base_url = collector_cfg.get("base_url", "")
        self.api_key = collector_cfg.get("api_key", "")
        self.timeout = collector_cfg.get("timeout", 10)
        self.retry_count = collector_cfg.get("retry_count", 3)
        self.retry_delay = collector_cfg.get("retry_delay", 2)
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        })

    def fetch_temperature_data(
        self,
        zone_ids: List[str],
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        batch_size: int = 100
    ) -> List[Dict]:
        if start_time is None:
            start_time = datetime.now() - timedelta(hours=2)
        if end_time is None:
            end_time = datetime.now()

        all_data = []
        for zone_id in zone_ids:
            offset = 0
            while True:
                params = {
                    "zone_id": zone_id,
                    "start_time": start_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end_time": end_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "limit": batch_size,
                    "offset": offset
                }
                batch = self._request_with_retry("/temperature/query", params)
                if not batch:
                    break
                all_data.extend(batch)
                if len(batch) < batch_size:
                    break
                offset += batch_size
        logger.info(f"Fetched {len(all_data)} raw records from IoT platform")
        return all_data

    def _request_with_retry(self, endpoint: str, params: Dict) -> Optional[List[Dict]]:
        url = f"{self.base_url}{endpoint}"
        for attempt in range(self.retry_count):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
                resp.raise_for_status()
                return resp.json().get("data", [])
            except requests.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}/{self.retry_count}): {e}")
                if attempt < self.retry_count - 1:
                    time.sleep(self.retry_delay)
        logger.error(f"Failed to fetch data from {endpoint} after {self.retry_count} attempts")
        return None
