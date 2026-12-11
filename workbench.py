import csv
import io
import json
import os
import pathlib
import re
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'config.json'
PROFILES_PATH = ROOT / 'profiles.json'
RESULTS_PATH = ROOT / 'results.jsonl'
CATALOG_PATH = ROOT / 'catalog.json'

DEFAULT_CONFIG = {
    'ui_host': '127.0.0.1',
    'ui_port': 8795,
    'default_llama_port': 8797,
    'models_dir': '',
    'runtimes_dir': './runtimes',
    'auto_open_browser': True,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.is_file():
        try:
            user_cfg = json.loads(CONFIG_PATH.read_text(encoding='utf8'))
            if isinstance(user_cfg, dict):
                cfg.update(user_cfg)
        except Exception as e:
            print(f'Warning: Failed to parse {CONFIG_PATH.name}: {e}', file=sys.stderr)
    if os.environ.get('SQUIRREL_UI_PORT'):
        cfg['ui_port'] = int(os.environ['SQUIRREL_UI_PORT'])
    if os.environ.get('SQUIRREL_LLAMA_PORT'):
        cfg['default_llama_port'] = int(os.environ['SQUIRREL_LLAMA_PORT'])
    if os.environ.get('SQUIRREL_MODELS_DIR'):
        cfg['models_dir'] = os.environ['SQUIRREL_MODELS_DIR']
    if os.environ.get('SQUIRREL_RUNTIMES_DIR'):
        cfg['runtimes_dir'] = os.environ['SQUIRREL_RUNTIMES_DIR']
    return cfg


CONFIG = load_config()
UI_HOST = str(CONFIG.get('ui_host') or '127.0.0.1')
PORT = int(CONFIG.get('ui_port') or 8795)
DEFAULT_LLAMA_PORT = int(CONFIG.get('default_llama_port') or 8797)

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

try:
    import psutil
except ImportError:
    psutil = None

lock = threading.Lock()
proc = None
logs = []
busy = False
telemetry = {}
active_config = {}
active_port = DEFAULT_LLAMA_PORT
runtime_cache = {}
server_instance = None
active_chat_resp = None
cancel_event = threading.Event()


def resolve_cfg_path(val):
    if not val:
        return None
    p = pathlib.Path(val).expanduser()
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    return p


def load_profiles():
    if not PROFILES_PATH.is_file():
        return []
    try:
        data = json.loads(PROFILES_PATH.read_text(encoding='utf8'))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_profiles(profiles):
    PROFILES_PATH.write_text(json.dumps(profiles, indent=2), encoding='utf8')


def inspect_runtime(exe_path_str):
    p = pathlib.Path(exe_path_str)
    if not p.is_file():
        return {'path': exe_path_str, 'exists': False, 'error': 'Executable not found'}
    stat = p.stat()
    cache_key = (str(p.resolve()), stat.st_mtime_ns)
    if cache_key in runtime_cache:
        return runtime_cache[cache_key]

    version_text = 'Unknown'
    build_num = None
    commit = None
    try:
        out = subprocess.check_output(
            [str(p), '--version'],
            stderr=subprocess.STDOUT,
            text=True,
            errors='replace',
            timeout=5,
            creationflags=NO_WINDOW,
        )
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        version_text = ' | '.join(lines[:2]) if lines else 'Unknown'
        m_build = re.search(r'build\s+(\d+)', out, re.I)
        if m_build:
            build_num = int(m_build.group(1))
        m_commit = re.search(r'commit\s+([0-9a-fA-F]+)', out, re.I)
        if m_commit:
            commit = m_commit.group(1)
    except Exception as e:
        version_text = f'Version check failed: {e}'

    parent = p.parent
    cuda_dlls = sorted(
        f.name for f in parent.iterdir()
        if f.is_file() and f.suffix.lower() == '.dll'
        and any(tok in f.name.lower() for tok in ('cuda', 'cublas', 'cudart'))
    )
    cuda_ver = None
    for dll in cuda_dlls:
        m = re.search(r'(?:cudart|cublas)64_(\d+)\.dll', dll, re.I)
        if m:
            cuda_ver = f'CUDA {m.group(1)}'
            break

    info = {
        'path': str(p.resolve()),
        'exists': True,
        'version': version_text,
        'build': build_num,
        'commit': commit,
        'cuda_version': cuda_ver,
        'cuda_dlls': cuda_dlls,
        'qwen4_ready_build': bool(build_num and build_num >= 12973),
    }
    runtime_cache[cache_key] = info
    return info


def discover_runtimes():
    candidates = []
    rt_dir = resolve_cfg_path(CONFIG.get('runtimes_dir') or './runtimes')
    if rt_dir and rt_dir.exists():
        candidates.append(rt_dir)
    which_exe = shutil.which('llama-server') or shutil.which('llama-server.exe')
    if which_exe:
        candidates.append(pathlib.Path(which_exe))

    found = []
    seen = set()
    for c in candidates:
        if c.is_file():
            rp = str(c.resolve()).lower()
            if rp not in seen:
                seen.add(rp)
                found.append(inspect_runtime(str(c)))
        elif c.is_dir():
            for exe in c.rglob('llama-server.exe'):
                rp = str(exe.resolve()).lower()
                if rp not in seen:
                    seen.add(rp)
                    found.append(inspect_runtime(str(exe)))
    return found


def sample():
    global telemetry
    if psutil:
        psutil.cpu_percent(interval=None)
    while True:
        d = {'ts': time.time()}
        if psutil:
            try:
                m = psutil.virtual_memory()
                s = psutil.swap_memory()
                d.update(
                    cpu=psutil.cpu_percent(interval=None),
                    ram=m.used / 2**30,
                    ram_total=m.total / 2**30,
                    swap=s.used / 2**30,
                    swap_total=s.total / 2**30,
                    swap_percent=s.percent,
                )
                io_c = psutil.disk_io_counters()
                if io_c:
                    d['disk_read_bytes'] = io_c.read_bytes
                    d['disk_write_bytes'] = io_c.write_bytes
            except Exception:
                pass
        try:
            a = subprocess.check_output(
                [
                    'nvidia-smi',
                    '--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu,power.draw',
                    '--format=csv,noheader,nounits',
                ],
                text=True,
                timeout=3,
                creationflags=NO_WINDOW,
            ).splitlines()[0].split(', ')
            d.update(
                gpu=a[0],
                vram=float(a[1]),
                vram_total=float(a[2]),
                gpu_util=float(a[3]),
                temp=float(a[4]),
                power=float(a[5]) if a[5].replace('.', '', 1).isdigit() else None,
            )
        except Exception:
            pass
        telemetry = d
        time.sleep(2)


def readlog(p):
    for line in p.stdout:
        with lock:
            logs.append(line.rstrip())
            del logs[:-600]


def request_llama(path, body=None, timeout=None):
    req = urllib.request.Request(
        f'http://127.0.0.1:{active_port}' + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={'Content-Type': 'application/json'},
    )
    return urllib.request.urlopen(req, timeout=timeout or (600 if body else 2))


def query_server_metrics():
    metrics = {
        'ctx_allocated': active_config.get('context'),
        'ctx_used': None,
        'speculative_supported': False,
        'speculative_stats': None,
    }
    try:
        with request_llama('/slots', timeout=1.5) as r:
            slots = json.loads(r.read().decode())
            if isinstance(slots, list) and slots:
                s0 = slots[0]
                if isinstance(s0.get('n_ctx'), (int, float)):
                    metrics['ctx_allocated'] = s0['n_ctx']
                if isinstance(s0.get('n_past'), (int, float)):
                    metrics['ctx_used'] = s0['n_past']
                elif isinstance(s0.get('next_token'), dict) and isinstance(s0['next_token'].get('n_past'), (int, float)):
                    metrics['ctx_used'] = s0['next_token']['n_past']
                if isinstance(s0.get('speculative'), dict) and any(v is not None for v in s0['speculative'].values()):
                    metrics['speculative_supported'] = True
                    metrics['speculative_stats'] = s0['speculative']
                elif isinstance(s0.get('draft_n'), (int, float)):
                    metrics['speculative_supported'] = True
                    metrics['speculative_stats'] = {'draft_n': s0['draft_n']}
    except Exception:
        pass
    return metrics


def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(('127.0.0.1', port)) == 0


def stop_llama():
    global proc
    with lock:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        proc = None


def browse_dialog(mode, initialdir=''):
    init = (initialdir or '').strip()
    if len(init) == 2 and init[1] == ':':
        init += '\\'
    if init and os.path.isfile(init):
        init = os.path.dirname(init)
    if not init or not os.path.isdir(init):
        fallback = resolve_cfg_path(CONFIG.get('models_dir'))
        init = str(fallback) if (fallback and fallback.is_dir()) else os.path.expanduser('~')

    code = r"""
import os, sys, tkinter as tk
from tkinter import filedialog
mode = sys.argv[1]
init = sys.argv[2] if len(sys.argv) > 2 else ''
if not init or not os.path.isdir(init):
    init = None
root = tk.Tk()
root.withdraw()
root.attributes('-topmost', True)
root.update()
if mode == 'folder':
    res = filedialog.askdirectory(initialdir=init, title='Select Folder')
elif mode == 'exe':
    res = filedialog.askopenfilename(initialdir=init, title='Select llama-server.exe', filetypes=[('Executable', '*.exe'), ('All files', '*.*')])
else:
    res = filedialog.askopenfilename(initialdir=init, title='Select GGUF File', filetypes=[('GGUF models', '*.gguf'), ('All files', '*.*')])
root.destroy()
print(res or '')
"""
    py_exe = pathlib.Path(sys.executable)
    pyw_exe = py_exe.with_name('pythonw.exe')
    runner = str(pyw_exe if pyw_exe.is_file() else py_exe)
    try:
        out = subprocess.check_output(
            [runner, '-c', code, mode, init],
            stderr=subprocess.STDOUT,
            text=True,
            timeout=120,
        ).strip()
        return out
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f'File dialog error: {e.output.strip() or e}')


def read_history():
    if not RESULTS_PATH.is_file():
        return []
    rows = []
    for line in RESULTS_PATH.read_text(encoding='utf8').splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, format, *args):
        pass

    def reply(self, d, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(d).encode())

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == '/config':
            return self.reply({
                'ui_host': UI_HOST,
                'ui_port': PORT,
                'default_llama_port': DEFAULT_LLAMA_PORT,
                'models_dir': CONFIG.get('models_dir') or '',
                'runtimes_dir': CONFIG.get('runtimes_dir') or './runtimes',
            })

        if path == '/state':
            running = bool(proc and proc.poll() is None)
            ready = False
            server_metrics = None
            if running:
                try:
                    with request_llama('/health', timeout=1.5) as r:
                        ready = r.status == 200
                except Exception:
                    pass
                if ready and not busy:
                    server_metrics = query_server_metrics()
            return self.reply({
                'telemetry': telemetry,
                'logs': logs[-150:],
                'running': running,
                'ready': ready,
                'busy': busy,
                'ui_port': PORT,
                'port': active_port,
                'default_port': DEFAULT_LLAMA_PORT,
                'active_config': active_config if running else {},
                'server_metrics': server_metrics,
                'psutil_available': psutil is not None,
            })

        if path == '/catalog':
            if not CATALOG_PATH.is_file():
                return self.reply([])
            return self.reply(json.loads(CATALOG_PATH.read_text(encoding='utf8')))

        if path == '/profiles':
            return self.reply(load_profiles())

        if path == '/runtimes':
            return self.reply(discover_runtimes())

        if path == '/history':
            return self.reply(read_history())

        if path == '/export':
            qs = urllib.parse.parse_qs(parsed.query)
            fmt = (qs.get('format') or ['json'])[0].lower()
            rows = read_history()
            if fmt == 'csv':
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(['date', 'label', 'model', 'runtime_build', 'ttft_s', 'total_s', 'prompt_tps', 'gen_tps', 'prompt_tokens', 'completion_tokens', 'peak_vram_mib', 'peak_ram_gib'])
                for r in rows:
                    t = r.get('timings') or {}
                    u = r.get('usage') or {}
                    pk = r.get('peak_sampled') or {}
                    w.writerow([
                        r.get('date'), r.get('label'), r.get('model'),
                        (r.get('runtime') or {}).get('build'),
                        r.get('ttft'), r.get('seconds'),
                        t.get('prompt_per_second'), t.get('predicted_per_second'),
                        u.get('prompt_tokens'), u.get('completion_tokens'),
                        pk.get('vram'), pk.get('ram'),
                    ])
                data = buf.getvalue().encode('utf8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/csv; charset=utf-8')
                self.send_header('Content-Disposition', 'attachment; filename="squirrel_workbench_results.csv"')
                self.end_headers()
                self.wfile.write(data)
                return
            if fmt == 'md':
                lines = ['# Squirrel Labs Model Workbench — Benchmark Export\n',
                         '| Date | Label | Model | Build | TTFT (s) | Total (s) | Prompt t/s | Gen t/s | Peak VRAM (MiB) |',
                         '|---|---|---|---|---:|---:|---:|---:|---:|']
                for r in rows:
                    t = r.get('timings') or {}
                    pk = r.get('peak_sampled') or {}
                    m_name = pathlib.Path(r.get('model', '')).name if r.get('model') else ''
                    bld = (r.get('runtime') or {}).get('build') or '—'
                    ptps = f"{t['prompt_per_second']:.2f}" if isinstance(t.get('prompt_per_second'), (int, float)) else '—'
                    gtps = f"{t['predicted_per_second']:.2f}" if isinstance(t.get('predicted_per_second'), (int, float)) else '—'
                    pv = f"{pk['vram']:.0f}" if isinstance(pk.get('vram'), (int, float)) else '—'
                    lines.append(f"| {r.get('date')} | {r.get('label')} | {m_name} | {bld} | {r.get('ttft')} | {r.get('seconds')} | {ptps} | {gtps} | {pv} |")
                data = '\n'.join(lines).encode('utf8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/markdown; charset=utf-8')
                self.send_header('Content-Disposition', 'attachment; filename="squirrel_workbench_results.md"')
                self.end_headers()
                self.wfile.write(data)
                return
            data = json.dumps(rows, indent=2).encode('utf8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Disposition', 'attachment; filename="squirrel_workbench_results.json"')
            self.end_headers()
            self.wfile.write(data)
            return

        if path == '/':
            self.path = '/index.html'
        if self.path != '/index.html':
            return self.reply({'error': 'Not found'}, 404)
        super().do_GET()

    def do_POST(self):
        global proc, busy, active_config, active_port, active_chat_resp
        try:
            allowed_origins = (None, f'http://{UI_HOST}:{PORT}', f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}')
            if self.headers.get('Origin') not in allowed_origins:
                raise ValueError('Local origin only')
            length = int(self.headers.get('Content-Length', 0))
            d = json.loads(self.rfile.read(length) or b'{}')

            if self.path == '/browse':
                chosen = browse_dialog(d.get('mode', 'model'), d.get('initialdir', ''))
                return self.reply({'path': chosen})

            if self.path == '/runtime/inspect':
                return self.reply(inspect_runtime(d.get('exe', '')))

            if self.path == '/profiles':
                profiles = load_profiles()
                name = (d.get('name') or '').strip()
                if not name:
                    raise ValueError('Profile name is required')
                profiles = [p for p in profiles if p.get('name') != name]
                d['name'] = name
                profiles.append(d)
                save_profiles(profiles)
                return self.reply({'ok': True, 'profiles': profiles})

            if self.path == '/profiles/delete':
                name = d.get('name', '')
                profiles = [p for p in load_profiles() if p.get('name') != name]
                save_profiles(profiles)
                return self.reply({'ok': True, 'profiles': profiles})

            if self.path == '/scan':
                raw_root = (d.get('root') or '').strip()
                if not raw_root:
                    raise ValueError('Enter or browse a model folder first')
                root = pathlib.Path(raw_root).expanduser()
                if not root.exists():
                    raise ValueError(f'Folder does not exist: {root}')
                models = []
                projectors = []
                for p in sorted(root.rglob('*.gguf')):
                    if p.stat().st_size == 0:
                        continue
                    size_gib = round(p.stat().st_size / 2**30, 2)
                    item = {'path': str(p), 'name': p.name, 'size_gib': size_gib}
                    if re.search(r'mmproj', p.name, re.I):
                        projectors.append(item)
                    elif re.search(r'imatrix|engram|mtp|draft|dflash|ple-', p.name, re.I):
                        continue
                    elif re.search(r'-(\d{5})-of-\d{5}', p.name) and '-00001-of-' not in p.name:
                        continue
                    else:
                        models.append(item)
                return self.reply({'models': models, 'projectors': projectors})

            if self.path == '/start':
                with lock:
                    if proc and proc.poll() is None:
                        raise ValueError('Stop the current workbench model first')
                    target_port = int(d.get('port') or DEFAULT_LLAMA_PORT)
                    if target_port < 1024 or target_port > 65535:
                        raise ValueError('Port must be between 1024 and 65535')
                    if is_port_in_use(target_port):
                        raise ValueError(f'Port {target_port} is already in use by an external process. Stop that process or choose another port.')
                    exe = pathlib.Path(d.get('exe') or '')
                    model = pathlib.Path(d.get('model') or '')
                    if not exe.is_file() or not model.is_file():
                        raise ValueError('Select existing executable and model files')
                    if exe.name.lower() not in ('llama-server.exe', 'llama-server'):
                        raise ValueError('Choose llama-server.exe')

                    rt_info = inspect_runtime(str(exe))
                    ctx = int(d.get('context') or 4096)
                    layers = int(d.get('layers') if d.get('layers') not in (None, '') else 99)
                    cmd = [
                        str(exe.resolve()),
                        '-m', str(model.resolve()),
                        '--host', '127.0.0.1',
                        '--port', str(target_port),
                        '-c', str(ctx),
                        '-ngl', str(layers),
                        '-np', '1',
                        '--jinja',
                    ]
                    if d.get('moe') not in (None, ''):
                        cmd += ['--n-cpu-moe', str(int(d['moe']))]
                    if d.get('projector'):
                        proj = pathlib.Path(d['projector'])
                        if not proj.is_file():
                            raise ValueError(f'Vision projector not found: {proj}')
                        cmd += ['--mmproj', str(proj.resolve())]
                    if d.get('kv_k'):
                        cmd += ['-ctk', str(d['kv_k'])]
                    if d.get('kv_v'):
                        cmd += ['-ctv', str(d['kv_v'])]
                    if d.get('batch') not in (None, ''):
                        cmd += ['-b', str(int(d['batch']))]
                    if d.get('ubatch') not in (None, ''):
                        cmd += ['-ub', str(int(d['ubatch']))]
                    if d.get('flash_attn'):
                        cmd += ['-fa', 'on']
                    if d.get('lazy'):
                        cmd += ['--load-mode', 'mmap', '--lazy-mode', 'on']
                    if d.get('extra_args'):
                        cmd += shlex.split(d['extra_args'], posix=False)

                    logs.clear()
                    logs.append(subprocess.list2cmdline(cmd))
                    active_port = target_port
                    active_config = {
                        'profile_name': d.get('profile_name') or d.get('name') or '',
                        'exe': str(exe.resolve()),
                        'port': target_port,
                        'runtime': rt_info,
                        'model': str(model.resolve()),
                        'projector': d.get('projector') or '',
                        'context': ctx,
                        'layers': layers,
                        'moe': d.get('moe') if d.get('moe') not in (None, '') else '',
                        'kv_k': d.get('kv_k') or '',
                        'kv_v': d.get('kv_v') or '',
                        'batch': d.get('batch'),
                        'ubatch': d.get('ubatch'),
                        'flash_attn': bool(d.get('flash_attn')),
                        'lazy': bool(d.get('lazy')),
                        'extra_args': d.get('extra_args') or '',
                        'sampling': {
                            k: d[k] for k in ('max_tokens', 'temperature', 'top_p', 'top_k', 'min_p', 'repeat_penalty', 'presence_penalty', 'enable_thinking', 'reasoning_effort', 'seed')
                            if k in d
                        },
                    }
                    proc = subprocess.Popen(
                        cmd,
                        cwd=str(exe.resolve().parent),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        errors='replace',
                        creationflags=NO_WINDOW,
                    )
                    threading.Thread(target=readlog, args=(proc,), daemon=True).start()
                return self.reply({'ok': True, 'runtime': rt_info})

            if self.path == '/stop':
                cancel_event.set()
                if active_chat_resp is not None:
                    try:
                        active_chat_resp.close()
                    except Exception:
                        pass
                stop_llama()
                return self.reply({'ok': True})

            if self.path == '/cancel':
                cancel_event.set()
                if active_chat_resp is not None:
                    try:
                        active_chat_resp.close()
                    except Exception:
                        pass
                return self.reply({'ok': True, 'cancelled': True})

            if self.path == '/shutdown':
                cancel_event.set()
                if active_chat_resp is not None:
                    try:
                        active_chat_resp.close()
                    except Exception:
                        pass
                stop_llama()
                self.reply({'ok': True})
                if server_instance:
                    threading.Thread(target=server_instance.shutdown, daemon=True).start()
                return

            if self.path == '/chat':
                with lock:
                    if busy:
                        raise ValueError('Inference already running')
                    if not proc or proc.poll() is not None:
                        raise ValueError('Start a model first')
                    busy = True
                    cancel_event.clear()
                try:
                    t = time.perf_counter()
                    first = None
                    output = ''
                    reasoning = ''
                    finish_reason = None
                    timing = {}
                    usage = {}
                    peak = dict(telemetry)
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/x-ndjson')
                    self.end_headers()

                    def send(x):
                        self.wfile.write((json.dumps(x) + '\n').encode())
                        self.wfile.flush()

                    payload = {
                        'messages': d['messages'],
                        'stream': True,
                        'stream_options': {'include_usage': True},
                        'max_tokens': int(d.get('max_tokens', 2048)),
                        'temperature': float(d.get('temperature', 0.2)),
                    }
                    for opt_f, fn in (('top_p', float), ('top_k', int), ('min_p', float), ('repeat_penalty', float), ('presence_penalty', float), ('seed', int)):
                        val = d.get(opt_f)
                        if val not in (None, '', -1, '-1'):
                            payload[opt_f] = fn(val)
                    ctk = {}
                    if 'enable_thinking' in d and d['enable_thinking'] is not None:
                        ctk['enable_thinking'] = bool(d['enable_thinking'])
                    re_eff = d.get('reasoning_effort')
                    if re_eff in ('low', 'high', 'xhigh') and ctk.get('enable_thinking') is not False:
                        ctk['reasoning_effort'] = re_eff
                    if ctk:
                        payload['chat_template_kwargs'] = ctk

                    try:
                        r = request_llama('/v1/chat/completions', payload)
                        active_chat_resp = r
                        try:
                            for line in r:
                                if cancel_event.is_set():
                                    break
                                if not line.startswith(b'data: '):
                                    continue
                                raw = line[6:].strip()
                                if raw == b'[DONE]':
                                    break
                                j = json.loads(raw)
                                timing = j.get('timings') or timing
                                usage = j.get('usage') or usage
                                choices = j.get('choices') or []
                                if choices and choices[0].get('finish_reason'):
                                    finish_reason = choices[0]['finish_reason']
                                delta = choices[0].get('delta', {}) if choices else {}
                                c = delta.get('content') or ''
                                q = delta.get('reasoning_content') or ''
                                if (c or q) and first is None:
                                    first = time.perf_counter() - t
                                output += c
                                reasoning += q
                                for k in ('ram', 'vram', 'swap', 'cpu', 'gpu_util', 'power', 'temp'):
                                    if isinstance(telemetry.get(k), (int, float)):
                                        peak[k] = max(peak.get(k, telemetry[k]), telemetry[k])
                                send({'text': c, 'reasoning': q})
                        except Exception as stream_err:
                            if not cancel_event.is_set():
                                raise stream_err
                        finally:
                            active_chat_resp = None
                            try:
                                r.close()
                            except Exception:
                                pass

                        cancelled = cancel_event.is_set()
                        if cancelled:
                            finish_reason = 'cancelled'

                        srv_m = query_server_metrics()
                        result = {
                            'date': time.strftime('%Y-%m-%d %H:%M:%S'),
                            'label': d.get('label', 'chat'),
                            'model': d.get('model', ''),
                            'runtime': active_config.get('runtime', {}),
                            'config': {
                                k: active_config.get(k)
                                for k in ('context', 'layers', 'kv_k', 'kv_v', 'batch', 'ubatch', 'flash_attn', 'lazy', 'extra_args')
                            },
                            'seconds': round(time.perf_counter() - t, 3),
                            'ttft': round(first, 3) if first is not None else None,
                            'finish_reason': finish_reason,
                            'cancelled_by_owner': cancelled,
                            'request_params': {k: v for k, v in payload.items() if k not in ('messages', 'stream', 'stream_options')},
                            'timings': timing,
                            'usage': usage,
                            'server_metrics': srv_m,
                            'peak_sampled': peak,
                            'prompt': d['messages'],
                            'output': output,
                            'reasoning': reasoning,
                        }
                        with RESULTS_PATH.open('a', encoding='utf8') as f:
                            f.write(json.dumps(result) + '\n')
                        send({'result': result})
                    except Exception as e:
                        send({'error': str(e)})
                finally:
                    active_chat_resp = None
                    busy = False
                return

            return self.reply({'error': 'Unknown route'}, 404)
        except Exception as e:
            return self.reply({'error': str(e)}, 400)


if __name__ == '__main__':
    if is_port_in_use(PORT):
        print(f'Error: UI port {PORT} is already in use on {UI_HOST}.', file=sys.stderr)
        print('Stop the existing process or set "ui_port" in config.json (or SQUIRREL_UI_PORT).', file=sys.stderr)
        sys.exit(1)
    threading.Thread(target=sample, daemon=True).start()
    try:
        server_instance = ThreadingHTTPServer((UI_HOST, PORT), Handler)
    except OSError as e:
        print(f'Error: Could not bind {UI_HOST}:{PORT}: {e}', file=sys.stderr)
        sys.exit(1)
    print(f'Squirrel Labs Model Workbench: http://{UI_HOST}:{PORT} (default inference port {DEFAULT_LLAMA_PORT})', flush=True)
    if '--no-browser' not in sys.argv and CONFIG.get('auto_open_browser', True):
        import webbrowser
        webbrowser.open(f'http://{UI_HOST}:{PORT}')
    try:
        server_instance.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_llama()
