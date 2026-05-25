import requests
from requests.auth import HTTPBasicAuth
from typing import Optional


class ActuatorClient:
    """
    Thin HTTP client for Spring Boot Actuator endpoints.
    Handles auth, timeouts, and graceful missing-endpoint handling.
    """

    def __init__(self, base_url: str, username: Optional[str] = None, password: Optional[str] = None, timeout: int = 5):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.auth = HTTPBasicAuth(username, password) if username and password else None
        self.session = requests.Session()
        if self.auth:
            self.session.auth = self.auth

    def get(self, endpoint: str) -> Optional[dict]:
        """Fetch an actuator endpoint. Returns None if unavailable or unauthorized."""
        url = f"{self.base_url}/actuator/{endpoint.lstrip('/')}"
        try:
            response = self.session.get(url, timeout=self.timeout)
            if response.status_code == 200:
                return response.json()
            return None
        except requests.exceptions.ConnectionError:
            raise ConnectionError(f"Cannot connect to {self.base_url}. Is the app running?")
        except requests.exceptions.Timeout:
            raise TimeoutError(f"Timed out connecting to {self.base_url} (timeout={self.timeout}s)")
        except Exception:
            return None

    def available_endpoints(self) -> list[str]:
        """Return list of exposed actuator endpoint names."""
        data = self.get("")
        if not data or "_links" not in data:
            return []
        return [key for key in data["_links"].keys() if key != "self"]
