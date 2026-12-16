"""
LZString.decompressFromBase64, enough to read the data InteractiveHtmlBom
embeds in its HTML (pcbdata). Port of the reference JavaScript
(pieroxy/lz-string, MIT licence).
"""

_KEY = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
_REV = {c: i for i, c in enumerate(_KEY)}


def decompress_from_base64(data: str) -> str:
    if not data:
        return ""
    return _decompress(len(data), 32, lambda i: _REV[data[i]])


def _decompress(length, reset_value, get_next_value):
    dictionary = {0: 0, 1: 1, 2: 2}
    enlarge_in, dict_size, num_bits = 4, 4, 3
    result = []
    data_val, data_pos, data_index = get_next_value(0), reset_value, 1

    def bits(n):
        nonlocal data_val, data_pos, data_index
        value, power, max_power = 0, 1, 2 ** n
        while power != max_power:
            resb = data_val & data_pos
            data_pos >>= 1
            if data_pos == 0:
                data_pos = reset_value
                data_val = get_next_value(data_index) if data_index < length else 0
                data_index += 1
            if resb:
                value |= power
            power <<= 1
        return value

    nxt = bits(2)
    if nxt == 0:
        c = chr(bits(8))
    elif nxt == 1:
        c = chr(bits(16))
    else:
        return ""
    dictionary[3] = c
    w = c
    result.append(c)
    while True:
        if data_index > length:
            return ""
        c = bits(num_bits)
        if c == 0:
            dictionary[dict_size] = chr(bits(8))
            dict_size += 1
            c = dict_size - 1
            enlarge_in -= 1
        elif c == 1:
            dictionary[dict_size] = chr(bits(16))
            dict_size += 1
            c = dict_size - 1
            enlarge_in -= 1
        elif c == 2:
            return "".join(result)
        if enlarge_in == 0:
            enlarge_in = 2 ** num_bits
            num_bits += 1
        if c in dictionary:
            entry = dictionary[c]
        elif c == dict_size:
            entry = w + w[0]
        else:
            return ""
        result.append(entry)
        dictionary[dict_size] = w + entry[0]
        dict_size += 1
        enlarge_in -= 1
        w = entry
        if enlarge_in == 0:
            enlarge_in = 2 ** num_bits
            num_bits += 1
