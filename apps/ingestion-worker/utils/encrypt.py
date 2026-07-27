import base64
import hashlib
import os
 
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
 
 
def get_key(password: str) -> bytes:
    """
    Instantly turns any string into a valid 32-byte key using SHA-256.
    """
    return hashlib.sha256(password.encode("utf-8")).digest()
 
 
def encrypt_data(data: str, password: str) -> str:
    key = get_key(password)
    iv = os.urandom(12)  # 12 bytes is standard for GCM
 
    aesgcm = AESGCM(key)
    # Python returns (Ciphertext + Tag) combined
    ciphertext_with_tag = aesgcm.encrypt(iv, data.encode("utf-8"), None)
 
    # Extract parts to match TypeScript format: IV + Tag + Ciphertext
    tag = ciphertext_with_tag[-16:]
    ciphertext = ciphertext_with_tag[:-16]
 
    return base64.b64encode(iv + tag + ciphertext).decode("utf-8")
 
 