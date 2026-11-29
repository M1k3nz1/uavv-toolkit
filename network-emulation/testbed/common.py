import math
RATE = 20.0          # telemetry messages / s / UAV
PAD = 300            # payload padding (bytes) -> ~380 B JSON per message (~75 kbit/s per UAV incl. MQTT/TCP/IP)
V = 5.0              # cruise speed (m/s)
L = 100.0            # square side (m)
ALT = 30.0
UAVS = [1, 2, 3, 4, 5]

def truth(i, t):
    """ground-truth position/velocity of UAV i, t seconds after mission start (square survey loop)"""
    p = (V * t) % (4 * L)
    s = int(p // L)
    d = p - s * L
    if s == 0:
        x, y, vx, vy = d, 0.0, V, 0.0
    elif s == 1:
        x, y, vx, vy = L, d, 0.0, V
    elif s == 2:
        x, y, vx, vy = L - d, L, -V, 0.0
    else:
        x, y, vx, vy = 0.0, L - d, 0.0, -V
    return 20.0 * i + x, y, ALT, vx, vy

import socket as _s
_o = _s.create_connection
def _cc(*a, **k):
    s = _o(*a, **k)
    s.setsockopt(6, 1, 1)
    return s
_s.create_connection = _cc
