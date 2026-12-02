from hashlib import shake_256
from io import BytesIO
from secrets import randbits

from switch_system import Wire
from hash import H

SECURITY_BITS = 128
HASH_BYTES = SECURITY_BITS // 8
Label = tuple[int, ...]
ZERO_LABEL = (0,) * SECURITY_BITS


def random_label(k: int) -> Label:
    return tuple(randbits(k) for _ in range(SECURITY_BITS))


def random_delta(k: int) -> Label:
    return tuple(randbits(k) for _ in range(SECURITY_BITS - 1)) + (1,)


def add_scaled(label: Label, offset: Label, scale: int, k: int) -> Label:
    mask = (1 << k) - 1
    return tuple((x + scale * y) & mask for x, y in zip(label, offset))


def affine_sum(coefficients, labels: dict[Wire, Label], k: int) -> Label:
    total = ZERO_LABEL
    for wire, coefficient in coefficients.items():
        if wire in labels:
            total = add_scaled(total, labels[wire], coefficient, k)
    return total


def reduce_label(label: Label, k: int, shift: int) -> Label:
    mask = (1 << k) - 1
    return tuple((coordinate >> shift) & mask for coordinate in label)


def pack_label(label: Label, k: int) -> bytes:
    packed = 0
    for coordinate in label:
        packed = (packed << k) | coordinate
    return packed.to_bytes(HASH_BYTES * k, "big")


def unpack_label(encoded: bytes, k: int) -> Label:
    packed = int.from_bytes(encoded, "big")
    mask = (1 << k) - 1
    return tuple((packed >> shift) & mask for shift in range((SECURITY_BITS - 1) * k, -1, -k))


def read_label(stream: BytesIO, k: int) -> Label:
    return unpack_label(stream.read(HASH_BYTES * k), k)


def _hash(label: Label, k: int, domain: bytes, index: int, plane: int = 0) -> bytes:
    # We use SHAKE256 as the implementation of the hash function
    # I think it's technically not circular correlation robust so maybe TODO
    nonce = index.to_bytes(8, "big") + plane.to_bytes(8, "big")
    return shake_256(domain + nonce + pack_label(label, k)).digest(HASH_BYTES)


def switch_offset(control: Label, gate_id: int, k: int) -> Label:
    # Separate hash nonce for each bit plane
    label = pack_label(control, 1)
    gate = gate_id.to_bytes(8, "big")
    offset = ZERO_LABEL
    for plane in range(k):
        nonce = gate + plane.to_bytes(8, "big")
        bits = unpack_label(H(label, nonce), 1)
        offset = add_scaled(offset, bits, 1 << plane, k)
    return offset


def output_hash(label: Label, k: int, output_id: int) -> bytes:
    return _hash(label, k, b"D", output_id)
