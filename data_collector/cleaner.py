import numpy as np
from scipy import signal
from scipy.ndimage import median_filter
from typing import List, Dict, Tuple
from collections import defaultdict
import logging
from datetime import datetime

from data_collector.timestamp_utils import parse_iso_timestamp, normalize_timestamp

logger = logging.getLogger(__name__)


class DataCleaner:
    def __init__(self, zones_config: List[Dict]):
        self.zones = {z["zone_id"]: z for z in zones_config}
        self._global_min = -50.0
        self._global_max = 50.0

    def clean_and_denoise(self, raw_data: List[Dict]) -> Dict[str, List[Dict]]:
        grouped = self._group_by_zone(raw_data)
        cleaned = {}
        for zone_id, records in grouped.items():
            cleaned_records = self._clean_zone(zone_id, records)
            if cleaned_records:
                cleaned[zone_id] = cleaned_records
        logger.info(f"Cleaned data for {len(cleaned)} zones")
        return cleaned

    def _group_by_zone(self, data: List[Dict]) -> Dict[str, List[Dict]]:
        grouped = defaultdict(list)
        for record in data:
            zone_id = record.get("zone_id")
            if zone_id:
                grouped[zone_id].append(record)
        for zone_id in grouped:
            grouped[zone_id].sort(key=lambda x: x.get("timestamp", ""))
        return dict(grouped)

    def _clean_zone(self, zone_id: str, records: List[Dict]) -> List[Dict]:
        zone = self.zones.get(zone_id)
        if not zone:
            logger.warning(f"Unknown zone: {zone_id}, skipping")
            return []

        valid_records = self._filter_invalid(records, zone)
        if len(valid_records) < 3:
            logger.warning(f"Not enough valid records for zone {zone_id}: {len(valid_records)}")
            return valid_records

        denoised = self._apply_denoising(valid_records)
        smoothed = self._apply_smoothing(denoised)
        return smoothed

    def _filter_invalid(self, records: List[Dict], zone: Dict) -> List[Dict]:
        valid = []
        for rec in records:
            temp = rec.get("temperature")
            if temp is None:
                continue
            try:
                temp = float(temp)
            except (ValueError, TypeError):
                continue

            if temp < self._global_min or temp > self._global_max:
                logger.debug(f"Out of global range: {temp} for {rec.get('zone_id')}")
                continue

            lower = zone.get("temperature_lower", -50)
            upper = zone.get("temperature_upper", 50)
            margin = (upper - lower) * 0.5
            if temp < lower - margin or temp > upper + margin:
                logger.debug(f"Out of zone range with margin: {temp} for {zone['zone_id']}")
                continue

            rec["temperature"] = temp
            valid.append(rec)
        return valid

    def _apply_denoising(self, records: List[Dict]) -> List[Dict]:
        temps = np.array([r["temperature"] for r in records])
        window_size = min(5, len(temps) // 3 + 1)
        if window_size < 3:
            return records

        filtered = median_filter(temps, size=window_size)

        residuals = np.abs(temps - filtered)
        mad = np.median(residuals)
        if mad == 0:
            return records

        threshold = 3.0 * mad
        for i, rec in enumerate(records):
            if residuals[i] > threshold:
                rec["temperature"] = float(filtered[i])
                rec["denoised"] = True
        return records

    def _apply_smoothing(self, records: List[Dict]) -> List[Dict]:
        temps = np.array([r["temperature"] for r in records])
        if len(temps) < 5:
            return records

        window = min(7, len(temps) // 2)
        if window % 2 == 0:
            window += 1
        if window < 3:
            return records

        kernel = np.ones(window) / window
        smoothed = np.convolve(temps, kernel, mode="same")

        for i, rec in enumerate(records):
            rec["temperature"] = float(smoothed[i])
            rec["smoothed"] = True
        return records

    def extract_time_series(self, cleaned_data: Dict[str, List[Dict]], zone_id: str,
                            lookback_minutes: int = 60, sampling_interval: int = 60) -> Tuple[np.ndarray, np.ndarray]:
        records = cleaned_data.get(zone_id, [])
        if not records:
            return np.array([]), np.array([])

        timestamps = []
        temperatures = []
        for rec in records:
            try:
                ts = parse_iso_timestamp(rec["timestamp"])
                timestamps.append(ts)
                temperatures.append(rec["temperature"])
            except (KeyError, ValueError):
                continue

        if len(timestamps) < 2:
            return np.array([]), np.array([])

        return np.array(temperatures), np.array(timestamps)
