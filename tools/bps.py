"""BPS patches (the beat format): encoder and decoder.

The patch carries the CRC32 of the source, of the result and of itself, so a
patcher refuses a wrong ROM. Our encoder only uses SourceRead and TargetRead;
the decoder also reads SourceCopy and TargetCopy, written by other tools.
"""

from __future__ import annotations

import struct
import zlib

MAGIC = b"BPS1"
SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)


class BpsError(Exception):
    pass


def _write_num(n: int) -> bytes:
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def _read_num(data: bytes, pos: int) -> tuple[int, int]:
    value, shift = 0, 1
    while True:
        if pos >= len(data):
            raise BpsError("truncated patch")
        x = data[pos]
        pos += 1
        value += (x & 0x7F) * shift
        if x & 0x80:
            return value, pos
        shift <<= 7
        value += shift


def encode(source: bytes, target: bytes, metadata: bytes = b"") -> bytes:
    out = bytearray(MAGIC)
    out += _write_num(len(source)) + _write_num(len(target))
    out += _write_num(len(metadata)) + metadata
    i = 0
    while i < len(target):
        same = i < len(source) and source[i] == target[i]
        j = i
        while j < len(target) and (j < len(source) and source[j] == target[j]) == same:
            j += 1
        out += _write_num(((j - i - 1) << 2) | (SOURCE_READ if same else TARGET_READ))
        if not same:
            out += target[i:j]
        i = j
    out += struct.pack("<II", zlib.crc32(source), zlib.crc32(target))
    out += struct.pack("<I", zlib.crc32(bytes(out)))
    return bytes(out)


def decode(source: bytes, patch: bytes) -> bytes:
    if len(patch) < 4 + 3 + 12 or patch[:4] != MAGIC:
        raise BpsError("not a BPS patch")
    s_crc, t_crc, p_crc = struct.unpack("<III", patch[-12:])
    if zlib.crc32(patch[:-4]) != p_crc:
        raise BpsError("patch CRC32 mismatch: the patch file is damaged")
    if zlib.crc32(source) != s_crc:
        raise BpsError(
            f"source CRC32 mismatch: the ROM has {zlib.crc32(source):08x}, the patch wants {s_crc:08x}"
        )
    pos = 4
    source_size, pos = _read_num(patch, pos)
    target_size, pos = _read_num(patch, pos)
    meta_size, pos = _read_num(patch, pos)
    pos += meta_size
    if source_size != len(source):
        raise BpsError("source size mismatch")
    end = len(patch) - 12
    target = bytearray()
    source_rel = target_rel = 0
    while pos < end:
        data, pos = _read_num(patch, pos)
        mode, length = data & 3, (data >> 2) + 1
        if mode == SOURCE_READ:
            start = len(target)
            if start + length > len(source):
                raise BpsError("SourceRead past the end of the source")
            target += source[start : start + length]
        elif mode == TARGET_READ:
            if pos + length > end:
                raise BpsError("TargetRead past the end of the patch")
            target += patch[pos : pos + length]
            pos += length
        else:
            delta, pos = _read_num(patch, pos)
            delta = -(delta >> 1) if delta & 1 else delta >> 1
            if mode == SOURCE_COPY:
                source_rel += delta
                if source_rel < 0 or source_rel + length > len(source):
                    raise BpsError("SourceCopy outside the source")
                target += source[source_rel : source_rel + length]
                source_rel += length
            else:
                target_rel += delta
                if target_rel < 0 or target_rel >= len(target):
                    raise BpsError("TargetCopy outside the target")
                for _ in range(length):  # byte per byte: the copy may overlap
                    target.append(target[target_rel])
                    target_rel += 1
    if len(target) != target_size:
        raise BpsError("target size mismatch")
    if zlib.crc32(target) != t_crc:
        raise BpsError("target CRC32 mismatch")
    return bytes(target)
