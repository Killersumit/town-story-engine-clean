"""Text progress bar + live stats (pure Python; Jupyter clear_output, else \\r overwrite)."""
import io, shutil, subprocess, sys, time
try:
    from IPython.display import clear_output
    IN_JUPYTER = True
except Exception:
    clear_output, IN_JUPYTER = None, False
WIDTH = 160

def fmt_time(sec):
    if sec is None or sec != sec or sec < 0: return "--:--"
    sec = int(sec); h, rem = divmod(sec, 3600); m, s = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%02d:%02d" % (m, s)

def read_gpu_stats():
    """[(util%, vram_used_gb, vram_total_gb), ...]; [] when nvidia-smi is unavailable."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3)
        out = []
        for line in (r.stdout.splitlines() if r.returncode == 0 else []):
            p = [x.strip() for x in line.split(",")]
            try: out.append((float(p[0]), float(p[1]) / 1024.0, float(p[2]) / 1024.0))
            except (ValueError, IndexError): pass
        return out
    except Exception: return []

def read_ram_gb():
    """(used_gb, total_gb) via psutil, falling back to /proc/meminfo."""
    try:
        import psutil; vm = psutil.virtual_memory()
        return vm.used / 1073741824.0, vm.total / 1073741824.0
    except Exception: pass
    try:
        d = {}
        with open("/proc/meminfo", encoding="utf8") as f:
            for line in f:
                k, _, v = line.partition(":")
                if k in ("MemTotal", "MemAvailable"): d[k] = float(v.split()[0])
        total = d.get("MemTotal", 0.0)
        return max(0.0, total - d.get("MemAvailable", 0.0)) / 1048576.0, total / 1048576.0
    except Exception: return 0.0, 0.0

def read_disk_gb(path):
    """(used_gb, total_gb) or None if path is unavailable."""
    try:
        du = shutil.disk_usage(path)
        return du.used / 1073741824.0, du.total / 1073741824.0
    except Exception: return None

class ProgressBar:
    def __init__(self, label="Working", total=None, unit="items", disk_path="/kaggle/tmp",
                 show_stats=True):
        self.label, self.total, self.unit = label, total, unit
        self.disk_path, self.show_stats = disk_path, show_stats
        self.start, self.current, self.extra = time.time(), 0, ""
        self.rate = self.eta = None
        self.finished, self._snapshot = False, ""

    def _line(self, current, extra, rate, eta):
        elapsed = max(0.0, time.time() - self.start)
        num = lambda x: "%d" % x if float(x).is_integer() else "%.1f" % x
        if isinstance(self.total, (int, float)):
            prog = "%s/%s %s" % (num(current), num(self.total), self.unit)
        else:
            prog = "%s %s" % (num(current), self.unit)
        head = ("%s %s" % (self.label, prog)) if self.label else prog
        if rate is None: rate = elapsed / current if current else 0.0
        if eta is None and isinstance(self.total, (int, float)) and rate:
            eta = max(0.0, self.total - current) * rate
        parts = ([str(extra)] if extra else [])
        parts += ["%.2f s/fr" % rate, "ETA " + fmt_time(eta), "el " + fmt_time(elapsed)]
        if self.show_stats:
            gpus = read_gpu_stats()
            if gpus:
                fmt = ["%d%%/%d%%" % (round(u), round((100.0 * used / tot) if tot else 0.0))
                       for u, used, tot in gpus]
                parts.append("GPU " + ",".join(fmt))
            ru, rt = read_ram_gb()
            if rt: parts.append("RAM %.1f/%.1fG" % (ru, rt))
            dk = read_disk_gb(self.disk_path) if self.disk_path else None
            if dk: parts.append("tmp %.1f/%.1fG" % dk)
        line = "[TSE " + head + " | " + " | ".join(parts) + "]"
        return line if len(line) <= WIDTH else line[:WIDTH - 1] + "]"

    def _emit(self, line, newline=False):
        if IN_JUPYTER and clear_output is not None:
            clear_output(wait=True)
            print(line, end="\n" if newline else "", flush=True)
        else:
            sys.stdout.write("\r" + line.ljust(WIDTH) + ("\n" if newline else ""))
            sys.stdout.flush()

    def update(self, current, extra="", rate=None, eta=None):
        self.current, self.extra, self.rate, self.eta = current, extra, rate, eta
        self._snapshot = self._line(current, extra, rate, eta)
        self._emit(self._snapshot)
        return self._snapshot

    def finish(self, extra=""):
        self._snapshot = self._line(self.current, extra or self.extra, self.rate, self.eta)
        self._emit(self._snapshot, newline=True)
        self.finished = True
        return self._snapshot

    def snapshot(self):
        return self._snapshot

def _self_test():
    global IN_JUPYTER
    saved = {n: globals()[n] for n in ("read_gpu_stats", "read_ram_gb", "read_disk_gb")}
    globals().update(read_gpu_stats=lambda: [(78.0, 12.0, 15.0)],
                     read_ram_gb=lambda: (6.1, 12.7), read_disk_gb=lambda p: (12.3, 60.0))
    old_j, old_out, buf, samples = IN_JUPYTER, sys.stdout, io.StringIO(), []
    IN_JUPYTER, sys.stdout = False, buf
    try:
        bar = ProgressBar(label="Test", total=60, unit="steps")
        for i in range(1, 61):
            bar.update(i, extra="step %d" % i)
            if i in (20, 40, 60): samples.append(bar.snapshot())
        bar.finish("done")
        line, captured = bar.snapshot(), buf.getvalue()
    finally:
        sys.stdout, IN_JUPYTER = old_out, old_j
        globals().update(saved)
    ok = ("Test" in line and "60/60" in line and "steps" in line and "done" in line
          and isinstance(line, str) and len(line) <= 200
          and all(c not in line for c in ("\x1b", "<", "\n", "\r"))
          and captured.endswith("\n") and "SELF-TEST" not in line)
    for s in samples: print("sample:", s)
    if not ok:
        print("SELF-TEST FAILED: %r" % line, file=sys.stderr); return 1
    print("SELF-TEST OK"); return 0

if __name__ == "__main__":
    sys.exit(_self_test() if "--test" in sys.argv else (print("usage: --test") or 0))
