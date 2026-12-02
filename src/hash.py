from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

_AES = Cipher(algorithms.AES(bytes(16)), modes.ECB())


def _xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b, strict=True))


def H(label: bytes, nonce: bytes) -> bytes:
    """AES-128 TMMO is considered a CCRH as cited in the paper. """
    if len(label) != 16 or len(nonce) != 16:
        raise ValueError("H requires a 16-byte label and a 16-byte tweak")

    aes = _AES.encryptor()
    inner = aes.update(label)
    outer = aes.update(_xor(inner, nonce))
    aes.finalize()
    return _xor(outer, inner)