"""Interactive, account-free Windows VPS sizing check. No trading API is installed."""
import ctypes as c
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
import traceback

# An updated measurement script can run inside a subfolder of the same
# isolated runtime. The terminal and Tcl libraries stay beside Python.
HERE = Path(sys.executable).resolve().parent
TEMPLATE = HERE / 'base' / 'terminal64.exe'
STAGES = (1, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16)
MIB = 1024 * 1024


def cpu_time():
    idle, kernel, user = (c.c_ulonglong() for _ in range(3))
    if not c.windll.kernel32.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user)):
        raise c.WinError()
    return idle.value, kernel.value + user.value


def process_time(child):
    created, ended, kernel, user = (c.c_ulonglong() for _ in range(4))
    if not c.windll.kernel32.GetProcessTimes(
            c.c_void_p(int(child._handle)), c.byref(created), c.byref(ended),
            c.byref(kernel), c.byref(user)):
        raise c.WinError()
    return kernel.value + user.value


def cpu_shares(previous, current):
    # All counters are 100 ns ticks. Use total time across logical CPUs, so
    # processes on separate cores share the same denominator as the host.
    idle, total, mt5, workers = (end - start for start, end in zip(previous, current))
    if total <= 0:
        return None
    busy = total - idle
    # Other includes the OS, GUI, harness and untracked child processes.
    # The reads are sequential, so tiny negative residuals can occur.
    return tuple(round(100 * v / total, 1) for v in (busy, mt5, workers, max(0, busy-mt5-workers)))


class BudgetStop(Exception):
    """A measured stage met a predefined cutoff. Always run cleanup."""


def machine():
    class Memory(c.Structure):
        _fields_ = [('length', c.c_ulong), ('load', c.c_ulong), ('total', c.c_ulonglong),
                    ('free', c.c_ulonglong), ('extra', c.c_ulonglong * 5)]
    stats = Memory()
    stats.length = c.sizeof(stats)
    if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(stats)):
        raise c.WinError()
    return stats.total // MIB, stats.free // MIB


def p95(data):
    return sorted(data)[math.ceil(len(data) * .95) - 1]


def workload():
    # Only the test-native broker adapter is connected. No credentials,
    # gateway or MetaTrader Python extension are distributed with the check.
    import importlib.util
    if importlib.util.find_spec('MetaTrader5') is not None:
        raise RuntimeError('Expected an isolated Python runtime')
    from test_p2_account_messages import AccountMessageTests
    while True:
        account = AccountMessageTests()
        try:
            account.setUp()
            calls = []
            send = account.f.m.order_send

            def simulated(request):
                calls.append(time.perf_counter())
                return send(request)

            account.f.m.order_send = simulated
            print('ready', flush=True)
            if sys.stdin.readline().strip() != 'signal':
                return
            account.send('OPEN EXTRA GOLD BUYS', 10)
            if len(calls) != 2:
                raise RuntimeError('Expected two simulated sends')
            print(calls[-1], flush=True)
        finally:
            account.doCleanups()


def readiness(proc, timeout):
    return c.windll.user32.WaitForInputIdle(c.c_void_p(int(proc._handle)), timeout) == 0


def size_mib(root):
    if not root.is_dir() or root.is_junction() or root.is_symlink():
        return 0
    total = 0
    for folder, dirs, files in root.walk():
        dirs[:] = [n for n in dirs if not (folder / n).is_junction()]
        for filename in files:
            try:
                total += (folder / filename).stat().st_size
            except FileNotFoundError:
                continue
    return total // MIB


class Check:
    def __init__(self, report, display, stop, smoke=False):
        self.display, self.stop, self.smoke = display, stop, smoke
        self.report = report
        self.terms, self.workers, self.paths = [], [], []
        self.samples, self.rounds, self.summary = [], [], []
        self.previous = (*cpu_time(), 0, 0)
        self.next_sample = 0
        self.total, self.free = machine()
        self.root = None

    def note(self, line):
        self.display(line)
        with (self.report / 'summary.txt').open('a', encoding='utf8') as out:
            print(line, file=out)

    def sample(self, phase):
        if self.stop.is_set():
            raise RuntimeError('Stopped by operator')
        for child in self.terms + self.workers:
            if child.poll() is not None:
                raise RuntimeError('A test process stopped unexpectedly. Inspect the logs.')
        now = time.perf_counter()
        if now < self.next_sample:
            return
        self.next_sample = now + 1
        current = (*cpu_time(), sum(map(process_time, self.terms)), sum(map(process_time, self.workers)))
        shares = cpu_shares(self.previous, current)
        if shares is None:
            return
        self.previous = current
        cpu, mt5, workers, other = shares
        _, free = machine()
        disk = shutil.disk_usage(self.root).free // MIB
        self.samples.append((round(now-self.start, 2), len(self.terms), phase, cpu, free, disk,
                             mt5, workers, other))
        with (self.report / 'samples.csv').open('a') as f:
            print(*self.samples[-1], sep=',', file=f)
        if free < max(2048, self.total * .2) or disk < 8192:
            raise BudgetStop('RAM or disk reserve reached')
        if len(self.samples) >= 8 and min(r[3] for r in self.samples[-8:]) > 90:
            raise BudgetStop('Sustained CPU pressure')

    def wait(self, seconds, phase):
        end = time.perf_counter()+seconds
        while time.perf_counter() < end:
            self.sample(phase)
            self.stop.wait(.15)

    def add(self, index):
        from terminal_profile import profile_path
        folder = self.root / ('slot%02d' % index)
        folder.mkdir()
        profile = profile_path(os.environ['APPDATA'], folder)
        if profile.exists():
            raise RuntimeError('Test profile already exists')
        exe = folder / 'terminal64.exe'
        shutil.copyfile(TEMPLATE, exe)
        self.paths.append((folder, profile))
        started = time.perf_counter()
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = 6  # Minimized, isolated portable instance, no saved login.
        proc = subprocess.Popen([str(exe), '/portable', '/skipupdate'], cwd=folder, startupinfo=info)
        self.terms.append(proc)
        while not (readiness(proc, 180) and (profile/'origin.txt').is_file()):
            self.wait(.2, 'start')
            if time.perf_counter()-started > 35:
                raise RuntimeError('MT5 did not become ready within 35 seconds')
        if Path((profile/'origin.txt').read_text(encoding='utf-16').rstrip('\0')) != folder:
            raise RuntimeError('MT5 profile path mismatch')
        with (self.report / 'starts.csv').open('a') as f:
            print(index, round(time.perf_counter()-started, 2), sep=',', file=f)
        worker = subprocess.Popen([sys.executable, '-I', str(Path(__file__).resolve()), '--workload'],
            cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors, text=True,
            env={**os.environ, 'TMP':str(self.root), 'TEMP':str(self.root)})
        self.workers.append(worker)
        self.wait(.5, 'start')

    def receive(self, phase, timeout=15):
        # Read all responses concurrently. A broken child cannot block cleanup.
        results = queue.Queue()
        def read(child):
            results.put(child.stdout.readline().strip())
        for worker in self.workers:
            threading.Thread(target=read, args=(worker,), daemon=True).start()
        end = time.perf_counter()+timeout
        replies = []
        while len(replies) < len(self.workers):
            self.sample(phase)
            if time.perf_counter() > end:
                raise RuntimeError('Simulation deadline exceeded')
            try:
                replies.append(results.get(timeout=.15))
            except queue.Empty:
                pass
        return replies

    def stage(self, n):
        self.display('Starting %d isolated terminals and %d test processes...' % (n, n))
        for i in range(len(self.terms)+1, n+1):
            self.add(i)
        self.wait(2 if self.smoke else 20, 'warmup')
        # Separate a stable, open-terminal window from simulated signals.
        self.wait(1 if self.smoke else 12, 'idle')
        start = len(self.samples)
        rounds = 2 if self.smoke else 24
        bursts = []
        for idx in range(rounds):
            if self.receive('test') != ['ready'] * n:
                raise RuntimeError('Simulation synchronization failed')
            sent = time.perf_counter()
            for worker in self.workers:
                worker.stdin.write('signal\n')
                worker.stdin.flush()
            times = [(float(t)-sent)*1000 for t in self.receive('test')]
            bursts.append(max(times))
            with (self.report/'bursts.csv').open('a') as f:
                print(n,idx+1,round(min(times)),round(max(times)),sep=',',file=f)
            self.display('%d terminals  |  Round %d of %d  |  Last simulated send %d ms' %
                         (n, idx+1, rounds, max(times)))
            self.wait(max(.2, 2.5-(time.perf_counter()-sent)), 'test')
        rows = self.samples[start:]
        cpu = p95([r[3] for r in rows])
        free = min(r[4] for r in rows)
        disk = sum(size_mib(a)+size_mib(b) for a,b in self.paths)
        if any(p.poll() is not None for p in self.terms + self.workers):
            raise RuntimeError('A test process exited before the end of the stage')
        self.note('%5d %8.1f %11d %12.0f %10.0f %12d' % (n,cpu,free,p95(bursts),max(bursts),disk))
        if cpu > 80:
            raise BudgetStop(f'{n} terminals, CPU p95 {cpu:.1f}% above 80%')
        if free < self.total*.25:
            raise BudgetStop(f'{n} terminals, free RAM below 25%')
        if max(bursts)>3000:
            raise BudgetStop(f'{n} terminals, simulated dispatch exceeded 3 seconds')

    def close(self):
        from terminal_profile import remove_private_profile
        for p in self.workers:
            try:
                p.stdin.close()
            except OSError:
                pass
        # WM_CLOSE only for top-level windows belonging to this run's processes.
        callback = c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_void_p)
        @callback
        def request_close(hwnd, unused):
            pid = c.c_ulong()
            c.windll.user32.GetWindowThreadProcessId(c.c_void_p(hwnd), c.byref(pid))
            if any(p.pid == pid.value and p.poll() is None for p in self.terms):
                c.windll.user32.PostMessageW(c.c_void_p(hwnd), 0x10, 0, 0)
            return True
        c.windll.user32.EnumWindows(request_close, 0)
        deadline = time.monotonic()+9
        for p in self.workers + self.terms:
            try:
                p.wait(timeout=max(.1, deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                p.terminate()
                p.wait(timeout=8)
        for folder, profile in self.paths:
            for attempt in range(6):
                try:
                    remove_private_profile(folder)
                    break
                except OSError:
                    if attempt == 5:
                        raise
                    time.sleep(1)
            if profile.exists():
                raise RuntimeError('A disposable profile remains')

    def run(self):
        if hashlib.sha256(TEMPLATE.read_bytes()).hexdigest() != (HERE/'base/terminal.sha256').read_text().strip():
            raise RuntimeError('Template checksum mismatch')
        self.start = time.perf_counter()
        self.note('TradeHum  |  %s  |  %d CPUs  |  %d MiB RAM  |  %d MiB free' %
                  (os.environ['COMPUTERNAME'],os.cpu_count(),self.total,self.free))
        self.note('Real MT5, no login. TradeHum signals use a simulated broker. No orders.')
        for name,header in [('samples','seconds,terminals,phase,cpu_pct,free_mib,disk_free_mib,mt5_pct,worker_pct,other_pct'),
                            ('starts','index,start_s'),('bursts','slots,round,first_ms,last_ms')]:
            (self.report/(name+'.csv')).write_text(header+'\n')
        try:
            with TemporaryDirectory(prefix='TH-VPS-') as folder, (self.report/'errors.log').open('w') as self.errors:
                self.root = Path(folder).resolve()
                drive = shutil.disk_usage(folder)
                self.note('Volume %d GiB  |  %d GiB free' % (drive.total//2**30,drive.free//2**30))
                try:
                    self.wait(2 if self.smoke else 20, 'baseline')
                    self.note('Slots  CPU p95   Min MiB   Slow p95 ms   Worst ms   MT5 disk MiB')
                    for n in ((1,2) if self.smoke else STAGES):
                        self.stage(n)
                finally:
                    self.display('Closing only this test’s processes and profiles...')
                    self.close()
        except BudgetStop as reason:
            self.note('Limit reached. ' + str(reason))
            self.note('Test processes stopped. Disposable profiles and folders removed.')
            raise
        self.note('Test processes stopped. Disposable profiles and folders removed.')


def gui():
    os.environ['TCL_LIBRARY'] = str(HERE/'tcl'/'tcl8.6')
    os.environ['TK_LIBRARY'] = str(HERE/'tcl'/'tk8.6')
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title('TradeHum | Windows capacity check')
    root.geometry('750x470+10+28')
    root.attributes('-topmost',True)
    output = tk.Text(root,height=18,width=78,font=('Consolas',11),background='#171b20',foreground='#eaf7ee')
    output.pack(fill='both',expand=True,padx=12,pady=10)
    state = tk.StringVar(value='Up to 16 isolated terminals. No account credentials or live orders.')
    ttk.Label(root,textvariable=state).pack(pady=4)
    stop = threading.Event()
    events = queue.Queue()
    thread = None

    def run():
        report = HERE / time.strftime('Results-%Y%m%d-%H%M%S')
        try:
            report.mkdir()
            check = Check(report, events.put, stop)
            check.run()
            events.put('Completed. Results saved in '+report.name)
        except BudgetStop:
            events.put('Stopped at a safety limit. Results saved in '+report.name)
        except Exception as error:
            if report.is_dir():
                (report/'issue.txt').write_text(traceback.format_exc(),encoding='utf8')
            events.put('Stopped. '+str(error))
        finally:
            events.put(None)

    def action():
        nonlocal thread
        if thread:
            stop.set()
            button.config(state='disabled')
        else:
            thread=threading.Thread(target=run)
            thread.start()
            button.config(text='Stop and clean up')

    def poll():
        while not events.empty():
            line=events.get()
            if line is None:
                button.config(text='Close',state='normal',command=root.destroy)
                root.protocol('WM_DELETE_WINDOW',root.destroy)
                return
            state.set(line)
            if '  |  Round ' not in line and not line.startswith('Starting '):
                output.insert('end',line+'\n')
                output.see('end')
        root.after(150,poll)
    button=ttk.Button(root,text='Start capacity check',command=action)
    button.pack(pady=10)
    root.protocol('WM_DELETE_WINDOW',lambda:action() if thread else root.destroy())
    poll()
    root.mainloop()


if __name__ == '__main__':
    if sys.argv[1:] == ['--workload']:
        workload()
    elif sys.argv[1:] == ['--smoke']:
        folder = HERE / time.strftime('Smoke-%Y%m%d-%H%M%S')
        folder.mkdir()
        Check(folder, print, threading.Event(), smoke=True).run()
    elif not sys.argv[1:]:
        gui()
