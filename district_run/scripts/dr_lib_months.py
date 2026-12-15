def _ml():
    out = []; y, m = 2024, 4
    while (y, m) <= (2026, 11):
        out.append(f'{y}{m:02d}'); m += 1
        if m == 13: y, m = y + 1, 1
    return out
ML = _ml()
