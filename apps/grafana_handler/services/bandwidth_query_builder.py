# bandwidth_payload.py

from datetime import datetime, timedelta, timezone
import json
from django.conf import settings
import re


class BandwidthQueryBuilder:
    """
    Builder untuk membuat payload query Grafana → Zabbix.
    Menghasilkan item seperti:
    - Interface ether1(): Bits received
    - Interface ether1(): Bits sent
    """

    direction_label = {
        "rx": "Bits received",
        "tx": "Bits sent",
    }

    def __init__(
        self,
        group,
        host,
        interface_name,
        direction,
        application="",
        interval="1h",
        datasource_uid=settings.GRAFANA_ZABBIX_UID
    ):
        self.group = group
        self.host = host
        self.application = application
        self.interface_name = interface_name
        self.direction = direction.lower()
        self.interval = interval
        self.datasource_uid = datasource_uid

        if self.direction not in self.direction_label:
            raise ValueError("direction harus 'rx' atau 'tx'")

    def build(self):
        """Return JSON payload untuk Grafana query ke Zabbix."""
        
        # Format item sesuai tampilan Zabbix ke Grafana
        item_filter = f"Interface {self.interface_name}(): {self.direction_label[self.direction]}"
        from_ts, to_ts, hours = self.make_range(self.interval)
        
        payload = {
            "queries": [
                {
                    "refId": "A",
                    "datasource": {
                        "type": "alexanderzobnin-zabbix-datasource",
                        "uid": self.datasource_uid
                    },
                    "queryType": "0",
                    "group": {"filter": self.group},
                    "host": {"filter": self.host},
                    "application": {"filter": self.application},
                    "item": {"filter": item_filter},
                    "options": {
                        "disableDataAlignment": False,
                        "showDisabledItems": False,
                        "skipEmptyValues": False,
                        "useZabbixValueMapping": False
                    },
                    "resultFormat": "time_series",
                    "intervalMs": 60000,
                    "maxDataPoints": 500,
                    "datasourceId": 1,
                }
            ],
            "range": {
                "from": from_ts.isoformat().replace("+00:00", "Z"),
                "to": to_ts.isoformat().replace("+00:00", "Z"),
                "raw": {
                    "from": "now" + "-" + self.interval,
                    "to": "now"
                }
            },
            "from": str(int(from_ts.timestamp() * 1000)),
            "to": str(int(to_ts.timestamp() * 1000))
        }

        return payload
    
    def make_range(self, hours_str: str):
        match = re.match(r"(\d+)h$", hours_str)
        if not match:
            raise ValueError("Format harus 'Nh' misalnya '1h', '2h', '6h'")
        
        hours = int(match.group(1))

        now = datetime.now(timezone.utc)
        start = now - timedelta(hours=hours)
        return start, now, hours
