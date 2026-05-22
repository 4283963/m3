import yaml
import json
import os
from pathlib import Path


class ConfigLoader:
    def __init__(self, config_path="config/config.yaml"):
        self.config_path = config_path
        self._config = None
        self._zones = None

    @property
    def config(self):
        if self._config is None:
            self._load_config()
        return self._config

    @property
    def zones(self):
        if self._zones is None:
            self._load_zones()
        return self._zones

    def _load_config(self):
        config_file = Path(self.config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        with open(config_file, "r", encoding="utf-8") as f:
            self._config = yaml.safe_load(f)

    def _load_zones(self):
        zones_path = self.config.get("data_collector", {}).get("zones_config_path", "config/zones.json")
        zones_file = Path(zones_path)
        if not zones_file.exists():
            raise FileNotFoundError(f"Zones config file not found: {zones_path}")
        with open(zones_file, "r", encoding="utf-8") as f:
            self._zones = json.load(f)

    def get_zone(self, zone_id):
        for zone in self.zones:
            if zone["zone_id"] == zone_id:
                return zone
        return None

    def get_zones_by_truck(self, truck_id):
        return [z for z in self.zones if z["truck_id"] == truck_id]
