import gzip, struct


def read(raw):
    d = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw

    def v(t, i):
        if t in (1, 2, 3, 4, 5, 6):
            f = {1: ">b", 2: ">h", 3: ">i", 4: ">q", 5: ">f", 6: ">d"}[t]
            return struct.unpack_from(f, d, i)[0], i + struct.calcsize(f)
        if t == 8:
            n = struct.unpack_from(">H", d, i)[0]; return d[i + 2:i + 2 + n], i + 2 + n
        if t in (7, 11, 12):
            n = struct.unpack_from(">i", d, i)[0]; c = {7: "b", 11: "i", 12: "q"}[t]
            return struct.unpack_from(f">{n}{c}", d, i + 4), i + 4 + n * struct.calcsize(c)
        if t == 9:
            e, n = d[i], struct.unpack_from(">i", d, i + 1)[0]; i += 5; o = []
            for _ in range(n): x, i = v(e, i); o.append(x)
            return (e, o), i
        o = {}
        while d[i]:
            tt = d[i]; n = struct.unpack_from(">H", d, i + 1)[0]; k = d[i + 3:i + 3 + n].decode(); x, i = v(tt, i + 3 + n); o[k] = (tt, x)
        return o, i + 1
    return v(10, 3 + struct.unpack_from(">H", d, 1)[0])[0]


def write(root):
    def s(b): return struct.pack(">H", len(b)) + b

    def v(t, x):
        if t in (1, 2, 3, 4, 5, 6): return struct.pack({1: ">b", 2: ">h", 3: ">i", 4: ">q", 5: ">f", 6: ">d"}[t], x)
        if t == 8: return s(x)
        if t in (7, 11, 12): return struct.pack(">i", len(x)) + struct.pack(f">{len(x)}" + {7: "b", 11: "i", 12: "q"}[t], *x)
        if t == 9: return bytes([x[0]]) + struct.pack(">i", len(x[1])) + b"".join(v(x[0], y) for y in x[1])
        return b"".join(bytes([tt]) + s(k.encode()) + v(tt, y) for k, (tt, y) in x.items()) + b"\x00"
    return gzip.compress(b"\x0a\x00\x00" + v(10, root))
