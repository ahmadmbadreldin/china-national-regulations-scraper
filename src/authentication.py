"""Generate the public caller headers used by the gov.cn JavaScript client."""
from __future__ import annotations

import base64
from urllib.parse import quote

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding


PUBLIC_KEY_DER_B64 = (
    "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCWGTHvPbNkzQNxTJwSZbsgHKyL"
    "l/OK11kCZNmVVSFK3lUbmHgh7Ain1gdaf7G/ETh/wQm/9BAO/U36yWPizzlwHCUcW"
    "JXBRsY10PsnYIlBXH/cjqQaEbmEghxcjdYtLtkudoMfoMDiJk+tPC7UEZd8TI2u26v"
    "ttNF++6tHi1HdeQIDAQAB"
)
PUBLIC_APP_SECRET = "f8f49ea85885466598c5261f7f8607fb"
PUBLIC_APP_NAME = "规章库"


def _encrypt(value: str) -> str:
    key = serialization.load_der_public_key(base64.b64decode(PUBLIC_KEY_DER_B64))
    encrypted = key.encrypt(value.encode("utf-8"), padding.PKCS1v15())
    return quote(base64.b64encode(encrypted).decode("ascii"), safe="")


def caller_headers() -> dict[str, str]:
    return {"athenaAppKey": _encrypt(PUBLIC_APP_SECRET), "athenaAppName": quote(PUBLIC_APP_NAME, safe="")}

