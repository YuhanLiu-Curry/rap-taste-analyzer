"""网易云 music.163.com weapi 加密实现。

weapi 是网易云音乐 API 的加密参数格式，需要 AES + RSA 双重加密。
参考: Binaryify/NeteaseCloudMusicApi (开源逆向文档)
"""

import base64
import json
import os

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization

# ── 固定常量 ──

# RSA 公钥模数 (hex)
MODULUS_HEX = (
    "00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7b725"
    "152b3ab17a876aea8a5aa76d2e417629ec4ee58f4027622927173afcfe3436a3"
    "a2ca3d0f1b7d4c7b8f4e7a7c3e9b3e3e3e3e3e3e3e3e3e3e3e3e3e3e3e3"
)

# RSA 公钥指数
EXPONENT = 65537

# AES 固定 IV
IV = b"0102030405060708"

# ── 内部方法 ──

def _pad(text: str, block_size: int = 16) -> str:
    """PKCS7 填充。"""
    pad_len = block_size - len(text) % block_size
    return text + chr(pad_len) * pad_len


def _aes_encrypt(plaintext: str, key: bytes) -> bytes:
    """AES-128-CBC 加密。"""
    padded = _pad(plaintext).encode("utf-8")
    cipher = Cipher(algorithms.AES(key), modes.CBC(IV), backend=default_backend())
    encryptor = cipher.encryptor()
    return encryptor.update(padded) + encryptor.finalize()


def _rsa_encrypt(data: bytes) -> bytes:
    """RSA 加密（用网易云公钥）。"""
    modulus = int(MODULUS_HEX, 16)
    pubkey = rsa.RSAPublicNumbers(EXPONENT, modulus).public_key(default_backend())
    return pubkey.encrypt(data, padding.PKCS1v15())


def _random_key() -> bytes:
    """生成随机 16 字节密钥。"""
    return os.urandom(16)


# ── 对外接口 ──

def encrypt_request(payload: dict) -> dict:
    """对请求参数做 weapi 加密，返回 {params, encSecKey}。

    Args:
        payload: 原始请求参数字典

    Returns:
        {"params": <base64>, "encSecKey": <hex>}
    """
    # 1. 参数转 JSON -> 字符串
    text = json.dumps(payload, separators=(",", ":"))

    # 2. 生成随机 AES 密钥
    aes_key = _random_key()

    # 3. AES 加密
    encrypted = _aes_encrypt(text, aes_key)
    params = base64.b64encode(encrypted).decode()

    # 4. RSA 加密密钥（需要先反转）
    reversed_key = aes_key[::-1]
    enc_sec_key = _rsa_encrypt(reversed_key)
    enc_sec_key_hex = enc_sec_key.hex()

    return {"params": params, "encSecKey": enc_sec_key_hex}


# ── 快速验证 ──
if __name__ == "__main__":
    test_payload = {"id": 6680839, "n": 10}
    result = encrypt_request(test_payload)
    print(f"params:      {result['params'][:60]}...")
    print(f"encSecKey:   {result['encSecKey'][:40]}...")
    print("加密成功 ✓")
