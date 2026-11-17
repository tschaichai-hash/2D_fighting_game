"""碰撞判定。純函式、純數字，不依賴 pygame。
之後第 6 週要改寫成 C++ 時，只要保持這個介面不變就能直接替換。
矩形格式：(x, y, 寬, 高)
"""


def rects_overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah