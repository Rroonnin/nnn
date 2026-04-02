import requests
from django.conf import settings

class GrafanaService:

    @classmethod
    def query(cls, payload):
        url = f"{settings.GRAFANA_URL}/api/ds/query"
        timeout = int(getattr(settings, 'GRAFANA_REQUEST_TIMEOUT', 15))

        headers = {
            "Authorization": f"Bearer {settings.GRAFANA_TOKEN_BEARER}",
            "Content-Type": "application/json"
        }

        response = requests.post(url, json=payload, headers=headers, timeout=timeout)
        response.raise_for_status()

        return response.json()
