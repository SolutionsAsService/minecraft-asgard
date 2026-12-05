"""A small NBT reader and writer (gzip, big-endian), enough for Minecraft structure files. Stdlib only.

Values are (type_id, value) pairs:
  1 byte, 3 int, 6 double, 8 string, 9 list = (element_type_id, [values]), 10 compound = {name: (type_id, value)}, 11 int array.
"""

import gzip
import struct

END, BYTE, INT, DOUBLE, STRING, LIST, COMPOUND, INT_ARRAY = 0, 1, 3, 6, 8, 9, 10, 11


def _str(s):
    b = s.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def _write(out, t, v):
    """Append the payload of one value to the bytearray `out` (streaming: big structures stay small in memory)."""
    if t == BYTE:
        out += struct.pack(">b", v)
    elif t == INT:
        out += struct.pack(">i", v)
    elif t == DOUBLE:
        out += struct.pack(">d", v)
    elif t == STRING:
        out += _str(v)
    elif t == LIST:
        et, items = v
        out += struct.pack(">bi", et, len(items))
        for x in items:
            _write(out, et, x)
    elif t == COMPOUND:
        for name, (tt, vv) in v.items():
            out += struct.pack(">b", tt)
            out += _str(name)
            _write(out, tt, vv)
        out += b"\x00"
    elif t == INT_ARRAY:
        out += struct.pack(">i", len(v))
        for x in v:
            out += struct.pack(">i", x)
    else:
        raise ValueError(f"unsupported NBT type {t}")


def _payload(t, v):
    out = bytearray()
    _write(out, t, v)
    return bytes(out)


def dumps(root, name=""):
    """Gzip-compressed bytes of a root compound (a dict of name -> (type, value))."""
    out = bytearray(struct.pack(">b", COMPOUND))
    out += _str(name)
    _write(out, COMPOUND, root)
    return gzip.compress(bytes(out), 9, mtime=0)   # mtime 0: the same bytes every run


class _Reader:
    def __init__(self, data):
        self.d, self.i = data, 0

    def take(self, n):
        b = self.d[self.i:self.i + n]
        self.i += n
        return b

    def string(self):
        (n,) = struct.unpack(">H", self.take(2))
        return self.take(n).decode("utf-8")

    def payload(self, t):
        if t == BYTE:
            return struct.unpack(">b", self.take(1))[0]
        if t == 2:
            return struct.unpack(">h", self.take(2))[0]
        if t == INT:
            return struct.unpack(">i", self.take(4))[0]
        if t == 4:
            return struct.unpack(">q", self.take(8))[0]
        if t == 5:
            return struct.unpack(">f", self.take(4))[0]
        if t == 6:
            return struct.unpack(">d", self.take(8))[0]
        if t == STRING:
            return self.string()
        if t == LIST:
            et = struct.unpack(">b", self.take(1))[0]
            (n,) = struct.unpack(">i", self.take(4))
            return (et, [self.payload(et) for _ in range(n)])
        if t == COMPOUND:
            out = {}
            while True:
                tt = struct.unpack(">b", self.take(1))[0]
                if tt == END:
                    return out
                name = self.string()
                out[name] = (tt, self.payload(tt))
        if t == INT_ARRAY:
            (n,) = struct.unpack(">i", self.take(4))
            return [struct.unpack(">i", self.take(4))[0] for _ in range(n)]
        raise ValueError(f"unsupported NBT type {t}")


def loads(blob):
    """Read gzip NBT bytes; returns the root compound as {name: (type, value)}."""
    r = _Reader(gzip.decompress(blob))
    t = struct.unpack(">b", r.take(1))[0]
    assert t == COMPOUND, "root must be a compound"
    r.string()
    return r.payload(COMPOUND)
