import httpx
import logging
from typing import Optional, Dict, Any
import config

logger = logging.getLogger(__name__)

class PasarGuardClient:
    """
    Client for interacting with the PasarGuard Panel REST API.
    
    Note: While 'pasarguard-node-bridge' is the official library for connecting to Nodes,
    this bot requires management of the Panel itself (users, subscriptions), which is 
    handled via the Panel's REST API.
    """
    def __init__(self, token: str = None):
        self.base_url = config.PANEL_URL.rstrip('/')
        self.token = token
        self.token_type = "Bearer"
        self.client = httpx.AsyncClient(timeout=20.0, verify=False) # Increased timeout, disabled verify for self-signed certs

    async def close(self):
        await self.client.aclose()

    async def login(self, username, password) -> Optional[str]:
        """Authenticates with the panel and returns an access token."""
        # Endpoint based on standard PasarGuard/Marzban/X-UI panel structures
        # Often /api/admin/token or /api/token
        url = f"{self.base_url}/api/admin/token"
        data = {
            "username": username,
            "password": password
        }
        try:
            # Try form data first (OAuth2 standard)
            response = await self.client.post(url, data=data)
            response.raise_for_status()
            token_data = response.json()
            self.token = token_data.get("access_token")
            return self.token
        except Exception:
            # Fallback to JSON if form data fails
            try:
                response = await self.client.post(url, json=data)
                response.raise_for_status()
                token_data = response.json()
                self.token = token_data.get("access_token")
                return self.token
            except Exception as e:
                logger.error(f"Login failed: {e}")
                return None

    async def _get_headers(self):
        return {
            "Authorization": f"{self.token_type} {self.token}",
            "Accept": "application/json"
        }

    async def _request(self, method: str, endpoint: str, **kwargs) -> Optional[Any]:
        """Internal method to handle requests."""
        if not self.token:
            logger.error("No token provided for request.")
            return None
            
        url = f"{self.base_url}{endpoint}"
        headers = await self._get_headers()
        if 'headers' in kwargs:
            headers.update(kwargs.pop('headers'))

        try:
            response = await self.client.request(method, url, headers=headers, **kwargs)
            
            if response.status_code == 401:
                logger.warning("Token expired or invalid.")
                return None
            
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Request to {endpoint} failed with status {e.response.status_code}: {e.response.text}")
            return None
        except httpx.RequestError as e:
            logger.error(f"Request to {endpoint} failed (connection): {e}")
            return None

    async def get_system_stats(self) -> Optional[Dict]:
        return await self._request("GET", "/api/system")

    async def get_admin_me(self) -> Optional[Dict]:
        """Get current admin info"""
        return await self._request("GET", "/api/admin")

    async def get_users(self, offset: int = 0, limit: int = 20, search: str = None) -> Optional[Dict]:
        params = {"offset": offset, "limit": limit}
        if search:
            params["search"] = search
        return await self._request("GET", "/api/users", params=params)

    async def get_user(self, username: str) -> Optional[Dict]:
        return await self._request("GET", f"/api/user/{username}")

    async def create_user(self, username: str, data_limit: int = 0, expire: int = 0, status: str = "active", proxies: Dict = None) -> Optional[Dict]:
        payload = {
            "username": username,
            "data_limit": data_limit,
            "expire": expire,
            "status": status,
            "proxies": proxies or {}
        }
        return await self._request("POST", "/api/user", json=payload)

    async def update_user(self, username: str, **kwargs) -> Optional[Dict]:
        return await self._request("PUT", f"/api/user/{username}", json=kwargs)

    async def delete_user(self, username: str) -> bool:
        # Some panels return 204 No Content for delete, which has no JSON
        if not self.token: return False
        url = f"{self.base_url}/api/user/{username}"
        headers = await self._get_headers()
        try:
            response = await self.client.delete(url, headers=headers)
            return response.status_code in [200, 204]
        except Exception as e:
            logger.error(f"Delete user failed: {e}")
            return False

    async def reset_user_usage(self, username: str) -> bool:
        res = await self._request("POST", f"/api/user/{username}/reset")
        return res is not None

    async def renew_user(self, username: str, days: int = 30) -> bool:
        # This endpoint might differ. Assuming /api/user/{username}/renew or update expire
        # If specific renew endpoint exists:
        # return await self._request("POST", f"/api/user/{username}/renew", json={"days": days})
        
        # Or fetch, calculate new expire, and update
        user = await self.get_user(username)
        if not user: return False
        
        import time
        current_expire = user.get('expire', 0)
        now = int(time.time())
        if current_expire < now:
            new_expire = now + (days * 24 * 60 * 60)
        else:
            new_expire = current_expire + (days * 24 * 60 * 60)
            
        res = await self.update_user(username, expire=new_expire, status="active")
        return res is not None
