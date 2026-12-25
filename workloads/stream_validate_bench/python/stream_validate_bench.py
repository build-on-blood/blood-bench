#!/usr/bin/env python3
"""stream_validate_bench reference implementation (Python 3).

Deterministic mixed NDJSON + CSV stream, then structural validation.
Prints:
stream_validate records=<N> valid_json=<J> bad_json=<BJ> valid_csv=<C> bad_csv=<BC> bytes=<B> digest=<FNV1a64> sink=<S>
"""
from __future__ import annotations

import sys

MASK = (1 << 64) - 1
SEED = 0x2545F4914F6CDD1D
FNV_OFFSET = 14695981039346656037
FNV_PRIME = 1099511628211


def lcg_next(x: int) -> int:
    return (x * 6364136223846793005 + 1442695040888963407) & MASK


def fnv_step(h: int, b: int) -> int:
    return ((h ^ b) * FNV_PRIME) & MASK


def sink_step(s: int, v: int) -> int:
    return ((s ^ v) * FNV_PRIME) & MASK


class Gen:
    def __init__(self) -> None:
        self.x = SEED

    def next(self) -> int:
        self.x = lcg_next(self.x)
        return (self.x >> 33) & 0xFF


def letters(g: Gen, n: int) -> str:
    out = []
    for _ in range(n):
        out.append(chr(ord("a") + (g.next() % 26)))
    return "".join(out)


def make_line(g: Gen) -> bytes:
    kind = g.next() % 8
    n = g.next() % 1000
    word = letters(g, 3 + (g.next() % 6))
    if kind <= 2:
        line = '{"id":%d,"tag":"%s","vals":[%d,%d],"ok":true}' % (n, word, g.next(), g.next())
    elif kind == 3:
        bad = g.next() % 5
        if bad == 0:
            line = '{"id":%d,"tag":"%s}' % (n, word)  # unclosed string
        elif bad == 1:
            line = '{"id":%d,"tag":"%s\\q"}' % (n, word)  # bad escape
        elif bad == 2:
            line = '{"id":%d,"vals":[%d,%d}' % (n, g.next(), g.next())  # unbalanced
        elif bad == 3:
            line = '{"id":%d,}' % n  # trailing comma
        else:
            line = '{"id":%d,"ok":tru}' % n  # bad literal
    elif kind <= 5:
        if g.next() % 2 == 0:
            line = "%s,%d,%s,ok" % (word, n, letters(g, 4))
        else:
            line = '"%s,%d",%s,%d,ok' % (word, n, letters(g, 3), g.next())
    elif kind == 6:
        bad = g.next() % 4
        if bad == 0:
            line = "%s,%d,ok" % (word, n)  # too few columns
        elif bad == 1:
            line = "%s,%d,a,b,extra" % (word, n)  # too many columns
        elif bad == 2:
            line = '"%s,%d,a,b' % (word, n)  # unclosed quote
        else:
            line = '%s"x,%d,a,b' % (word, n)  # quote inside unquoted field
    else:
        line = '{"id":%d,"tag":"%s\\"%s","ok":false}' % (n, word, letters(g, 2))
    return (line + "\n").encode("ascii")


def generate(target: int) -> bytes:
    g = Gen()
    buf = bytearray()
    if target == 0:
        return b""
    while len(buf) < target:
        buf.extend(make_line(g))
    return bytes(buf)


def skip_ws(d: bytes, i: int) -> int:
    n = len(d)
    while i < n and d[i] in (32, 9, 10, 13):
        i += 1
    return i


def parse_string(d: bytes, i: int) -> int:
    # i at quote. returns index after string or -1
    n = len(d)
    if i >= n or d[i] != 34:
        return -1
    i += 1
    while i < n:
        b = d[i]
        if b == 34:
            return i + 1
        if b < 32:
            return -1
        if b == 92:
            if i + 1 >= n:
                return -1
            e = d[i + 1]
            if e in (34, 92, 47, 98, 102, 110, 114, 116):
                i += 2
                continue
            if e == 117:
                if i + 5 >= n:
                    return -1
                for k in range(2, 6):
                    c = d[i + k]
                    if not (48 <= c <= 57 or 97 <= c <= 102 or 65 <= c <= 70):
                        return -1
                i += 6
                continue
            return -1
        i += 1
    return -1


def parse_number(d: bytes, i: int) -> int:
    n = len(d)
    if i < n and d[i] == 45:
        i += 1
    if i >= n or not (48 <= d[i] <= 57):
        return -1
    if d[i] == 48:
        i += 1
        if i < n and 48 <= d[i] <= 57:
            return -1
    else:
        while i < n and 48 <= d[i] <= 57:
            i += 1
    if i < n and d[i] == 46:
        i += 1
        if i >= n or not (48 <= d[i] <= 57):
            return -1
        while i < n and 48 <= d[i] <= 57:
            i += 1
    if i < n and d[i] in (101, 69):
        i += 1
        if i < n and d[i] in (43, 45):
            i += 1
        if i >= n or not (48 <= d[i] <= 57):
            return -1
        while i < n and 48 <= d[i] <= 57:
            i += 1
    return i


def parse_value(d: bytes, i: int, depth: int) -> int:
    n = len(d)
    i = skip_ws(d, i)
    if i >= n:
        return -1
    b = d[i]
    if b == 123:
        if depth + 1 > 64:
            return -1
        i = skip_ws(d, i + 1)
        if i < n and d[i] == 125:
            return i + 1
        while True:
            i = skip_ws(d, i)
            i = parse_string(d, i)
            if i < 0:
                return -1
            i = skip_ws(d, i)
            if i >= n or d[i] != 58:
                return -1
            i = parse_value(d, i + 1, depth + 1)
            if i < 0:
                return -1
            i = skip_ws(d, i)
            if i < n and d[i] == 44:
                i += 1
                continue
            if i < n and d[i] == 125:
                return i + 1
            return -1
    if b == 91:
        if depth + 1 > 64:
            return -1
        i = skip_ws(d, i + 1)
        if i < n and d[i] == 93:
            return i + 1
        while True:
            i = parse_value(d, i, depth + 1)
            if i < 0:
                return -1
            i = skip_ws(d, i)
            if i < n and d[i] == 44:
                i += 1
                continue
            if i < n and d[i] == 93:
                return i + 1
            return -1
    if b == 34:
        return parse_string(d, i)
    if d.startswith(b"true", i):
        return i + 4
    if d.startswith(b"false", i):
        return i + 5
    if d.startswith(b"null", i):
        return i + 4
    if b == 45 or 48 <= b <= 57:
        return parse_number(d, i)
    return -1


def valid_json(line: bytes) -> bool:
    end = parse_value(line, 0, 0)
    if end < 0:
        return False
    end = skip_ws(line, end)
    return end == len(line)


def valid_csv(line: bytes) -> bool:
    n = len(line)
    cols = 1
    i = 0
    in_quotes = False
    after_quote = False
    field_start = True
    while i < n:
        b = line[i]
        if in_quotes:
            if b == 34:
                if i + 1 < n and line[i + 1] == 34:
                    i += 2
                    continue
                in_quotes = False
                after_quote = True
            elif b < 32 and b != 9:
                return False
            i += 1
            continue
        if after_quote:
            if b == 44:
                cols += 1
                after_quote = False
                field_start = True
                i += 1
                continue
            return False
        if b == 34:
            if not field_start:
                return False
            in_quotes = True
            field_start = False
            i += 1
            continue
        if b == 44:
            cols += 1
            field_start = True
            i += 1
            continue
        if b < 32 and b != 9:
            return False
        field_start = False
        i += 1
    if in_quotes:
        return False
    return cols == 4


def classify(line: bytes) -> int:
    i = 0
    while i < len(line) and line[i] in (32, 9):
        i += 1
    if i < len(line) and line[i] in (123, 91):
        return 1 if valid_json(line) else 2
    return 3 if valid_csv(line) else 4


def fnv1a(data: bytes) -> int:
    h = FNV_OFFSET
    for b in data:
        h = fnv_step(h, b)
    return h


def validate(data: bytes, rounds: int) -> tuple[int, int, int, int, int, int, int]:
    digest = fnv1a(data)
    sink = 0
    records = vj = bj = vc = bc = 0
    for _ in range(rounds):
        records = vj = bj = vc = bc = 0
        start = 0
        n = len(data)
        i = 0
        while i <= n:
            if i == n or data[i] == 10:
                if i > start:
                    line = data[start:i]
                    if line.endswith(b"\r"):
                        line = line[:-1]
                    if len(line) > 0:
                        code = classify(line)
                        records += 1
                        if code == 1:
                            vj += 1
                        elif code == 2:
                            bj += 1
                        elif code == 3:
                            vc += 1
                        else:
                            bc += 1
                        sink = sink_step(sink, code)
                        sink = sink_step(sink, len(line))
                start = i + 1
            i += 1
        sink = sink_step(sink, digest)
    return records, vj, bj, vc, bc, digest, sink


def main() -> int:
    target = 4194304
    rounds = 4
    if len(sys.argv) > 1:
        target = int(sys.argv[1])
    if len(sys.argv) > 2:
        rounds = int(sys.argv[2])
    if rounds == 0:
        rounds = 1
    data = generate(target)
    records, vj, bj, vc, bc, digest, sink = validate(data, rounds)
    sys.stdout.write(
        "stream_validate records=%d valid_json=%d bad_json=%d valid_csv=%d bad_csv=%d bytes=%d digest=%d sink=%d\n"
        % (records, vj, bj, vc, bc, len(data), digest, sink)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
