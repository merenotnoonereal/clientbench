import ctypes, gc, hashlib, importlib.util, json, os, queue, socket, struct, subprocess, sys, threading, time, urllib.request, zlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
OUT = HERE / "runs"; OUT.mkdir(exist_ok=True)
PACKS = HERE / "packs"; PACKS.mkdir(exist_ok=True)
LABEL, END, LOOPS = sys.argv[1], float((sys.argv + ["648"])[2]) if len(sys.argv) > 2 else 648.0, int(sys.argv[3]) if len(sys.argv) > 3 else 3
START = 26.0
JAVA = Path(os.environ["APPDATA"]) / "mcl/runtime/java-runtime-epsilon/bin/java.exe"
NR = HERE / "netreplay.py"
if not NR.exists(): NR = Path("F:/patchworkclient/java speedup/bench/netreplay.py")
s = importlib.util.spec_from_file_location("nr", NR)
nr = importlib.util.module_from_spec(s); s.loader.exec_module(nr)
_load = nr.load
start_cfg = []
def fetch(d):
    _, i = nr.read_varint(d); n, j = nr.read_varint(d, i + 16); k, m = nr.read_varint(d, j + n)
    url, sha = d[j:j + n].decode(), d[m:m + k].decode().lower()
    if (PACKS / f"{sha}.zip").exists(): return
    assert url.startswith("https://") and len(sha) == 40 and sha.isalnum(), "unexpected resource pack link"
    print("downloading the server resource pack from", url, flush=True)
    b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
    assert hashlib.sha1(b).hexdigest() == sha, "the resource pack has changed since the recording"
    (PACKS / f"{sha}.zip").write_bytes(b)
def load(path):
    fr, se, ca, me = _load(path)
    for f in fr:
        if f[2] == "minecraft:resource_pack_push": fetch(f[3])
    t0 = next(f[0] for f in fr if f[1] == "play")
    start_cfg.extend(f[3] for f in fr if f[2] == "minecraft:start_configuration")
    return fr, se, [c for c in ca if (c[0] - t0) / 1e9 <= END], me
nr.load = load
rec = nr.Recording(str(HERE / os.environ.get("PW_REC", "clientbench-hub-26.3.pwrec")), False, False, str(PACKS), "http://127.0.0.1:25600", START, END)
def frame(d):
    b = (nr.varint(len(d)) + zlib.compress(d, 1)) if len(d) >= rec.threshold else nr.varint(0) + d
    return nr.varint(len(b)) + b
events = [(t / 1e9, frame(d)) for t, d, w in rec.events]
fin = [d for d in rec.config if nr.read_varint(d)[0] == 3]
assert len(fin) == 1
login, config, finish, again = (b"".join(map(frame, rec.login)), b"".join(frame(d) for d in rec.config if d is not fin[0]),
                                frame(fin[0]), frame(start_cfg[0]))
cfg_alive = frame(nr.varint(4) + struct.pack(">q", 1))
PACK_FAIL = {1: "declined", 2: "download failed", 5: "invalid URL", 6: "reload failed", 7: "discarded"}
alive = frame(rec.keepalive)
rec.events = rec.frames = None
gc.collect(); gc.freeze()
nr.serve_packs(rec.packs, 25600)
ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)

def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def sampler(port):
    q = (f"$c=Get-NetTCPConnection -LocalPort {port} -RemotePort 25599 -ErrorAction SilentlyContinue|select -First 1;"
         "$p=Get-Process -Id $c.OwningProcess;\"$($p.Id)|$($p.Path)\"")
    out = subprocess.run(["powershell", "-NoProfile", "-c", q], capture_output=True, text=True, creationflags=0x08000000).stdout.strip()
    say("client", out)
    if not (JAVA.exists() and (HERE / "sampler/hubagent.jar").exists()) or os.environ.get("PW_SAMPLER") == "off":
        say("no sampler: measure with PresentMon"); return
    r = subprocess.run([str(JAVA), "-cp", str(HERE / "sampler"), "Attach", out.split("|")[0], str(HERE / "sampler/hubagent.jar"),
                        str(OUT / f"{LABEL}.frames.txt")], capture_output=True, text=True, creationflags=0x08000000)
    import ctypes.wintypes as w
    u, pid = ctypes.windll.user32, int(out.split("|")[0]); u.SetProcessDPIAware()
    def cb(h, _):
        o = w.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(o))
        if o.value == pid and u.IsWindowVisible(h):
            rc = w.RECT(); u.GetClientRect(h, ctypes.byref(rc)); say("window", rc.right, rc.bottom)
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)(cb), 0)
    say("sampler", r.stdout.strip() or r.stderr.strip()[-300:])

def session(sock):
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    port = sock.getpeername()[1]
    conn = nr.Conn(sock, -1)
    hs = conn.read_frame(); _, i = nr.read_varint(hs); proto, i = nr.read_varint(hs, i); n, i = nr.read_varint(hs, i)
    if nr.read_varint(hs, i + n + 2)[0] == 1:
        nr.serve_status(conn, proto)
        return False
    conn.read_frame()
    say("joined, protocol", proto)
    sock.sendall(conn.pack(nr.varint(3) + nr.varint(rec.threshold), False)); conn.threshold = rec.threshold
    sock.sendall(login); conn.wait_for(rec.login_ack, "login ack")
    seen, stop = queue.Queue(), threading.Event()
    def reader():
        try:
            while True:
                data = conn.read_frame()
                size, i = nr.read_varint(data)
                data = data[i:] if size == 0 else zlib.decompress(data[i:])
                pid, i = nr.read_varint(data)
                seen.put((pid, nr.read_varint(data, i + 16)[0] if pid == 6 and len(data) == i + 17 else None))
        except Exception as e:
            say("client connection closed:", e)
        stop.set()
    threading.Thread(target=reader, daemon=True).start()
    def wait(pid):
        end = time.time() + 60
        while time.time() < end and not stop.is_set():
            try:
                if seen.get(timeout=0.5)[0] == pid: return
            except queue.Empty: pass
        raise ConnectionError("no phase switch ack")
    def configure():
        sock.sendall(config)
        end, beat = time.time() + 600, time.time() + 5
        while time.time() < end and not stop.is_set():
            if time.time() > beat:
                sock.sendall(cfg_alive); beat = time.time() + 5
            try: pid, status = seen.get(timeout=0.5)
            except queue.Empty: continue
            if status == 0: say("resource pack loaded"); break
            if status in PACK_FAIL: raise ConnectionError("resource pack " + PACK_FAIL[status])
        else: raise ConnectionError("resource pack never loaded")
        sock.sendall(finish); wait(rec.config_ack)
    configure()
    threading.Thread(target=sampler, args=(port,), daemon=True).start()
    marks = []
    for loop in range(1, LOOPS + 1):
        if loop > 1:
            sock.sendall(again); wait(rec.reconfig_ack); configure()
        t0, wall, k = time.perf_counter(), time.time(), 0
        marks.append(wall); (OUT / f"{LABEL}.json").write_text(json.dumps({"loops": marks, "end": END}))
        say("loop", loop, "started")
        while k < len(events) and not stop.is_set():
            d = t0 + events[k][0] - time.perf_counter()
            if d > 0.002:
                time.sleep(min(d, 0.05)); continue
            now, batch = time.perf_counter() - t0 + 0.002, []
            while k < len(events) and events[k][0] <= now:
                batch.append(events[k][1]); k += 1
            sock.sendall(b"".join(batch))
        if stop.is_set():
            say("client left during loop", loop); return loop > 1
        while not seen.empty() and seen.qsize() > 100000: seen.get()
    say("ALL LOOPS DONE")
    for _ in range(3):
        sock.sendall(alive); time.sleep(1)
    return True

srv = socket.socket(); srv.bind(("127.0.0.1", 25599)); srv.listen(4)
say("READY", len(events), "events,", LOOPS, "loops")
while True:
    c, _ = srv.accept()
    try:
        done = session(c)
    except (ConnectionError, OSError, IndexError) as e:
        say("session ended:", repr(e)); done = False
    finally:
        c.close()
    if done: break
say("FINISHED"); os._exit(0)
