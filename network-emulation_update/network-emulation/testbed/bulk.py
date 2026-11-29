import sys, time, json, socket
mode = sys.argv[1]
if mode == "serve":
    host, ta, tb, out = sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((host, 5001)); s.listen(1); s.settimeout(float(tb - time.time() + 20))
    c, _ = s.accept(); c.settimeout(5.0)
    pts = []; n = 0
    while True:
        try:
            b = c.recv(65536)
        except Exception:
            break
        if not b:
            break
        n += len(b); pts.append((time.time(), n))
        if time.time() > tb + 2:
            break
    def cum(t):
        v = 0
        for tt, nn in pts:
            if tt <= t:
                v = nn
        return v
    g = (cum(tb) - cum(ta)) * 8.0 / (tb - ta) / 1000.0
    json.dump({"goodput_kbps": g, "bytes": n}, open(out, "w"))
else:
    src, host, tb = sys.argv[2], sys.argv[3], float(sys.argv[4])
    s = socket.socket(); s.bind((src, 0))
    for a in range(10):
        try:
            s.connect((host, 5001)); break
        except Exception:
            time.sleep(0.5)
    buf = b"x" * 16384
    try:
        while time.time() < tb + 1:
            s.sendall(buf)
    except Exception:
        pass
    s.close()
