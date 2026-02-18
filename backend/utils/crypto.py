from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
import base64
import os

AES_KEY_SIZE = 32  # 256 bits

def generate_encryption_key() -> bytes:
    """Generate a random AES-256 encryption key"""
    return get_random_bytes(AES_KEY_SIZE)

def encrypt_file(file_data: bytes, key: bytes) -> bytes:
    """Encrypt file data using AES-256 in EAX mode"""
    cipher = AES.new(key, AES.MODE_EAX)
    ciphertext, tag = cipher.encrypt_and_digest(file_data)
    
    # Combine nonce, tag, and ciphertext
    encrypted_data = cipher.nonce + tag + ciphertext
    return encrypted_data

def decrypt_file(encrypted_data: bytes, key: bytes) -> bytes:
    """Decrypt file data using AES-256 in EAX mode"""
    # Extract nonce, tag, and ciphertext
    nonce = encrypted_data[:16]
    tag = encrypted_data[16:32]
    ciphertext = encrypted_data[32:]
    
    cipher = AES.new(key, AES.MODE_EAX, nonce=nonce)
    plaintext = cipher.decrypt_and_verify(ciphertext, tag)
    return plaintext

def key_to_string(key: bytes) -> str:
    """Convert encryption key to base64 string for storage"""
    return base64.b64encode(key).decode('utf-8')

def string_to_key(key_str: str) -> bytes:
    """Convert base64 string back to encryption key"""
    return base64.b64decode(key_str)
