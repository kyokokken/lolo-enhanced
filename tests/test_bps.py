import random
import struct
import zlib

import pytest

from tools.bps import BpsError, _read_num, _write_num, decode, encode


def _pairs():
    rnd = random.Random(1988)
    for _ in range(200):
        n = rnd.choice([0, 1, 2, 100, 4096, 65552, rnd.randrange(0, 70000)])
        source = bytes(rnd.getrandbits(8) for _ in range(n))
        kind = rnd.choice(["same-size", "shorter", "longer", "equal"])
        target = bytearray(source)
        if kind == "shorter":
            target = target[: rnd.randrange(0, n + 1)]
        elif kind == "longer":
            target += bytes(rnd.getrandbits(8) for _ in range(rnd.randrange(1, 3000)))
        if kind != "equal" and target:
            for _ in range(rnd.randrange(0, 40)):
                i = rnd.randrange(len(target))
                target[i] = rnd.getrandbits(8)
        yield source, bytes(target)


def test_roundtrip_random():
    for source, target in _pairs():
        assert decode(source, encode(source, target)) == target


def test_identity_patch_is_small():
    source = bytes(range(256)) * 256
    assert len(encode(source, source)) < 32


def test_rejects_wrong_source():
    source = bytes(1000)
    patch = encode(source, b"\x01" + source[1:])
    with pytest.raises(BpsError, match="source CRC32"):
        decode(b"\x02" + source[1:], patch)


def test_rejects_corrupt_patch():
    source = bytes(range(200))
    patch = bytearray(encode(source, bytes(reversed(source))))
    patch[len(patch) // 2] ^= 0x55
    with pytest.raises(BpsError, match="patch CRC32"):
        decode(source, bytes(patch))


def test_header_and_footer():
    source, target = b"abcdef" * 50, b"abcxef" * 60
    patch = encode(source, target, metadata=b"lolo")
    assert patch[:4] == b"BPS1"
    s_crc, t_crc, p_crc = struct.unpack("<III", patch[-12:])
    assert s_crc == zlib.crc32(source)
    assert t_crc == zlib.crc32(target)
    assert p_crc == zlib.crc32(patch[:-4])


@pytest.mark.parametrize("n", [0, 1, 127, 128, 129, 16511, 16512, 16513, 2**32, 2**40 + 7])
def test_number_encoding(n):
    data = _write_num(n)
    value, end = _read_num(data, 0)
    assert value == n and end == len(data)


def test_known_number_bytes():
    # Reference values of the BPS format (beat/Floating IPS)
    assert _write_num(0) == b"\x80"
    assert _write_num(127) == b"\xff"
    assert _write_num(128) == b"\x00\x80"


def test_decodes_copy_actions():
    """SourceCopy and TargetCopy, written by hand: the decoder must read them (patches from other tools)."""
    source = b"0123456789"
    target = b"789" + b"ABAB" + b"0123"
    body = bytearray(b"BPS1" + _write_num(len(source)) + _write_num(len(target)) + _write_num(0))

    def action(mode, length):
        body.extend(_write_num(((length - 1) << 2) | mode))

    def rel(delta):
        body.extend(_write_num((abs(delta) << 1) | (1 if delta < 0 else 0)))

    action(2, 3); rel(7)                       # SourceCopy 3 from source[7]: "789"
    action(1, 2); body.extend(b"AB")           # TargetRead "AB"
    action(3, 2); rel(3)                       # TargetCopy 2 from target[3]: "AB"
    action(2, 4); rel(-10)                     # SourceCopy 4 from source[0]: "0123"
    body.extend(struct.pack("<II", zlib.crc32(source), zlib.crc32(target)))
    body.extend(struct.pack("<I", zlib.crc32(bytes(body))))
    assert decode(source, bytes(body)) == target
