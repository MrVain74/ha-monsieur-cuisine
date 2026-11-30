"""Pair a Smart using its displayed challenge and request a recipe on its display."""
from __future__ import annotations

import base64
import binascii
import json

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .grpcstatus import COMPANION_APP_NAME


def read_pairing_qr(text: str) -> dict[str, str]:
    """Read the manufacturer's QR text. Its pairing record stays opaque."""
    try:
        if not isinstance(text, str) or not 0 < len(text) <= 8192:
            raise ValueError
        code = json.loads(text)
        fields = ("deviceID", "aesKey", "iv", "cipherText")
        if not isinstance(code, dict) or any(
            not isinstance(code.get(k), str) or not code[k].strip() for k in fields
        ):
            raise ValueError
        if len(code["deviceID"]) > 256 or not code["deviceID"].isprintable():
            raise ValueError
        if len(_decode(code["aesKey"])) not in (16, 24, 32) or len(_decode(code["iv"])) != 16:
            raise ValueError
        return {k: code[k] for k in fields}
    except (ValueError, binascii.Error, RecursionError):
        raise ValueError("Invalid Smart pairing QR code") from None


def _decode(value: str) -> bytes:
    return base64.b64decode("".join(value.split()), validate=True)


def pairing_request(code: dict[str, str], companion_id: str) -> dict:
    key, iv = _decode(code["aesKey"]), _decode(code["iv"])

    def encrypt_identity(value: str) -> str:
        padder = padding.PKCS7(128).padder()
        padded = padder.update(value.encode("utf-8")) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        encrypted = encryptor.update(padded) + encryptor.finalize()
        return base64.b64encode(encrypted).decode("ascii")

    return {
        "Command": "PAIR",
        "DeviceId": code["deviceID"],
        "CompanionAppId": companion_id,
        "CompanionAppName": COMPANION_APP_NAME,
        "AesCompanionAppId": encrypt_identity(companion_id),
        "AesDeviceId": encrypt_identity(code["deviceID"]),
        "PairingRecord": code["cipherText"],
    }


def connect_request(device_id: str, companion_id: str) -> dict:
    """Fields emitted by the companion's paired Smart connection request model."""
    return {
        "Command": "CONNECT",
        "command": "CONNECT",
        "DeviceId": device_id,
        "CompanionAppId": companion_id,
        "CompanionAppName": COMPANION_APP_NAME,
        "user_id": 0,
        "timestamp": 0,
    }


def open_recipe_request(device_id: str, companion_id: str, recipe_id: int,
                        title: str, language: str) -> dict:
    recipe = {"RecipeId": recipe_id, "RecipeName": title, "language": language}
    # Both the recipe and the enclosing execute information are JSON strings
    # on the wire. The companion's request model serialises the latter too.
    execution = {"command": 2, "data": json.dumps(recipe, ensure_ascii=False, separators=(",", ":"))}
    return {
        "Command": "EXECUTE",
        "DeviceId": device_id,
        "CompanionAppId": companion_id,
        "CompanionAppName": COMPANION_APP_NAME,
        "ExecuteInfo": json.dumps(execution, ensure_ascii=False, separators=(",", ":")),
    }
