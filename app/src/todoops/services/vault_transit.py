"""All Vault Transit calls go through this module."""

import base64
from functools import lru_cache

import hvac
import requests
from hvac.exceptions import VaultError

from todoops.core.config import get_settings


class VaultUnavailableError(Exception):
    """Vault is unreachable or refused the request."""


class VaultTransit:
    def __init__(self, addr: str, token: str, key: str) -> None:
        self._client = hvac.Client(url=addr, token=token, timeout=5)
        self._key = key

    def encrypt(self, plaintext: str) -> str:
        encoded = base64.b64encode(plaintext.encode()).decode()
        try:
            response = self._client.secrets.transit.encrypt_data(name=self._key, plaintext=encoded)
        except (VaultError, requests.RequestException) as exc:
            raise VaultUnavailableError("encryption failed") from exc
        return str(response["data"]["ciphertext"])

    def decrypt(self, ciphertext: str) -> str:
        try:
            response = self._client.secrets.transit.decrypt_data(
                name=self._key, ciphertext=ciphertext
            )
        except (VaultError, requests.RequestException) as exc:
            raise VaultUnavailableError("decryption failed") from exc
        return base64.b64decode(response["data"]["plaintext"]).decode()

    def is_ready(self) -> bool:
        try:
            return bool(self._client.is_authenticated())
        except (VaultError, requests.RequestException):
            return False


@lru_cache
def get_transit() -> VaultTransit:
    settings = get_settings()
    return VaultTransit(
        settings.vault_addr,
        settings.vault_token.get_secret_value(),
        settings.vault_transit_key,
    )
