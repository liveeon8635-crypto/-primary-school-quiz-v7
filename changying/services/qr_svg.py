"""Small, dependency-free QR Code encoder and SVG renderer."""

from __future__ import annotations

from html import escape


# Version, total codewords, data codewords, RS block groups for error correction L.
_BLOCKS = {
    1: (26, 19, ((1, 26, 19),)),
    2: (44, 34, ((1, 44, 34),)),
    3: (70, 55, ((1, 70, 55),)),
    4: (100, 80, ((1, 100, 80),)),
    5: (134, 108, ((1, 134, 108),)),
    6: (172, 136, ((2, 86, 68),)),
    7: (196, 156, ((2, 98, 78),)),
    8: (242, 194, ((2, 121, 97),)),
    9: (292, 232, ((2, 146, 116),)),
    10: (346, 274, ((2, 86, 68), (2, 87, 69))),
}
_ALIGNMENT = {
    1: (), 2: (6, 18), 3: (6, 22), 4: (6, 26), 5: (6, 30),
    6: (6, 34), 7: (6, 22, 38), 8: (6, 24, 42), 9: (6, 26, 46),
    10: (6, 28, 50),
}


def _append_bits(bits: list[int], value: int, length: int) -> None:
    bits.extend((value >> shift) & 1 for shift in range(length - 1, -1, -1))


def _gf_multiply(left: int, right: int) -> int:
    product = 0
    for _ in range(8):
        if right & 1:
            product ^= left
        right >>= 1
        left <<= 1
        if left & 0x100:
            left ^= 0x11D
    return product


def _rs_remainder(data: list[int], degree: int) -> list[int]:
    generator = [1]
    root = 1
    for _ in range(degree):
        next_generator = [0] * (len(generator) + 1)
        for index, value in enumerate(generator):
            next_generator[index] ^= value
            next_generator[index + 1] ^= _gf_multiply(value, root)
        generator = next_generator
        root = _gf_multiply(root, 2)
    remainder = [0] * degree
    for value in data:
        factor = value ^ remainder.pop(0)
        remainder.append(0)
        for index in range(degree):
            remainder[index] ^= _gf_multiply(generator[index + 1], factor)
    return remainder


def _make_codewords(payload: bytes, version: int) -> list[int]:
    total, data_count, groups = _BLOCKS[version]
    bits: list[int] = []
    _append_bits(bits, 0b0100, 4)
    _append_bits(bits, len(payload), 8 if version < 10 else 16)
    for value in payload:
        _append_bits(bits, value, 8)
    capacity = data_count * 8
    bits.extend([0] * min(4, capacity - len(bits)))
    bits.extend([0] * ((-len(bits)) % 8))
    data = [sum(bits[offset + bit] << (7 - bit) for bit in range(8))
            for offset in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    while len(data) < data_count:
        data.append(pad[(len(data) - len(bits) // 8) % 2])

    blocks: list[tuple[list[int], list[int]]] = []
    for count, block_total, block_data in groups:
        for _ in range(count):
            start = sum(len(item[0]) for item in blocks)
            chunk = data[start:start + block_data]
            blocks.append((chunk, _rs_remainder(chunk, block_total - block_data)))
    interleaved = []
    for position in range(max(len(block[0]) for block in blocks)):
        interleaved.extend(block[0][position] for block in blocks if position < len(block[0]))
    for position in range(max(len(block[1]) for block in blocks)):
        interleaved.extend(block[1][position] for block in blocks if position < len(block[1]))
    assert len(interleaved) == total
    return interleaved


def _bch(value: int, polynomial: int, shift: int) -> int:
    value <<= shift
    remainder = value
    while remainder.bit_length() >= polynomial.bit_length():
        remainder ^= polynomial << (remainder.bit_length() - polynomial.bit_length())
    return value | remainder


def _format_bits(mask: int) -> int:
    return _bch((0b01 << 3) | mask, 0x537, 10) ^ 0x5412


def _penalty(matrix: list[list[bool]]) -> int:
    size = len(matrix)
    score = 0
    for row_index in range(size):
        for line in (matrix[row_index], [matrix[y][row_index] for y in range(size)]):
            run = 1
            for index in range(1, size):
                if line[index] == line[index - 1]:
                    run += 1
                else:
                    if run >= 5:
                        score += run - 2
                    run = 1
            if run >= 5:
                score += run - 2
            text = "0000" + "".join("1" if bit else "0" for bit in line) + "0000"
            score += text.count("10111010000") * 40 + text.count("00001011101") * 40
    for y in range(size - 1):
        for x in range(size - 1):
            if matrix[y][x] == matrix[y][x + 1] == matrix[y + 1][x] == matrix[y + 1][x + 1]:
                score += 3
    dark = sum(sum(row) for row in matrix)
    score += abs(dark * 20 - size * size * 10) // (size * size) * 10
    return score


def _matrix(codewords: list[int], version: int) -> list[list[bool]]:
    size = version * 4 + 17
    matrix: list[list[bool | None]] = [[None] * size for _ in range(size)]
    function: set[tuple[int, int]] = set()

    def put(x: int, y: int, value: bool) -> None:
        if 0 <= x < size and 0 <= y < size:
            matrix[y][x] = value
            function.add((x, y))

    def finder(cx: int, cy: int) -> None:
        for dy in range(-1, 8):
            for dx in range(-1, 8):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    distance = max(abs(dx - 3), abs(dy - 3))
                    put(x, y, distance != 2 and distance != 4)

    finder(0, 0)
    finder(size - 7, 0)
    finder(0, size - 7)
    for index in range(8, size - 8):
        put(6, index, index % 2 == 0)
        put(index, 6, index % 2 == 0)
    for cy in _ALIGNMENT[version]:
        for cx in _ALIGNMENT[version]:
            if (cx, cy) in function:
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)

    if version >= 7:
        version_bits = _bch(version, 0x1F25, 12)
        for index in range(18):
            bit = bool((version_bits >> index) & 1)
            a, b = size - 11 + index % 3, index // 3
            put(a, b, bit)
            put(b, a, bit)

    for index in range(6):
        put(8, index, False)
    put(8, 7, False)
    put(8, 8, False)
    put(7, 8, False)
    for index in range(9, 15):
        put(14 - index, 8, False)
    for index in range(8):
        put(size - 1 - index, 8, False)
    for index in range(8, 15):
        put(8, size - 15 + index, False)
    put(8, size - 8, True)

    bit_index = 0
    upward = True
    right = size - 1
    while right >= 1:
        if right == 6:
            right -= 1
        for vertical in range(size):
            y = size - 1 - vertical if upward else vertical
            for x in (right, right - 1):
                if (x, y) not in function:
                    matrix[y][x] = bool(
                        (codewords[bit_index // 8] >> (7 - bit_index % 8)) & 1
                    ) if bit_index < len(codewords) * 8 else False
                    bit_index += 1
        upward = not upward
        right -= 2

    best, best_score = None, None
    for mask in range(8):
        candidate = [row[:] for row in matrix]
        for y in range(size):
            for x in range(size):
                if (x, y) in function:
                    continue
                if (
                    (y + x) % 2 == 0,
                    y % 2 == 0,
                    x % 3 == 0,
                    (y + x) % 3 == 0,
                    (y // 2 + x // 3) % 2 == 0,
                    (y * x) % 2 + (y * x) % 3 == 0,
                    ((y * x) % 2 + (y * x) % 3) % 2 == 0,
                    ((y + x) % 2 + (y * x) % 3) % 2 == 0,
                )[mask]:
                    candidate[y][x] = not candidate[y][x]
        fmt = _format_bits(mask)

        def format_put(x: int, y: int, index: int) -> None:
            candidate[y][x] = bool((fmt >> index) & 1)

        for index in range(6):
            format_put(8, index, index)
        format_put(8, 7, 6)
        format_put(8, 8, 7)
        format_put(7, 8, 8)
        for index in range(9, 15):
            format_put(14 - index, 8, index)
        for index in range(8):
            format_put(size - 1 - index, 8, index)
        for index in range(8, 15):
            format_put(8, size - 15 + index, index)
        candidate[size - 8][8] = True
        score = _penalty(candidate)
        if best_score is None or score < best_score:
            best, best_score = candidate, score
    return [[bool(cell) for cell in row] for row in best]


def render_qr_svg(text: str, module_size: int = 6) -> str:
    """Return a standard QR Code Level L SVG for UTF-8/byte-mode text."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not isinstance(module_size, int) or module_size < 1:
        raise ValueError("module_size must be a positive integer")
    payload = text.encode("utf-8")
    version = next(
        (candidate for candidate, (_, capacity, _) in _BLOCKS.items()
         if len(payload) <= (capacity * 8 - 4 - (8 if candidate < 10 else 16)) // 8),
        None,
    )
    if version is None or len(payload) > 150:
        raise ValueError("text exceeds the supported 150-byte QR payload")
    matrix = _matrix(_make_codewords(payload, version), version)
    quiet = 4
    size = len(matrix)
    extent = (size + quiet * 2) * module_size
    path = " ".join(
        f"M{x + quiet},{y + quiet}h1v1h-1z"
        for y, row in enumerate(matrix)
        for x, dark in enumerate(row)
        if dark
    )
    label = escape(text, quote=True)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{extent}" height="{extent}" '
        f'viewBox="0 0 {size + quiet * 2} {size + quiet * 2}" role="img" '
        f'aria-label="QR code for {label}">'
        f'<rect width="100%" height="100%" fill="#fff"/>'
        f'<path d="{path}" fill="#000" shape-rendering="crispEdges"/>'
        f'</svg>'
    )


__all__ = ["render_qr_svg"]
