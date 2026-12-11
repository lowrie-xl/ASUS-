"""Aura Studio 启动器。

做三件事：
1. 在 127.0.0.1 的随机空闲端口上，把内嵌的 aura-studio.html 托管起来
   （页面需要 http:// 来源才能直连 LightingService 的 REST 接口，file:// 会被浏览器拦）。
2. 用 Edge / Chrome 的 app 模式打开一个独立窗口：没有地址栏、没有标签栏，
   任务栏图标取自页面 favicon，看起来就是一个普通桌面程序。
3. 窗口关掉就整个退出，顺手把 Aura 的控制权释放掉。

打包：py -m PyInstaller --onefile --windowed --add-data "aura-studio.html;." app.py
"""

import ctypes
import ctypes.wintypes as wt
import os
import socket
import subprocess
import sys
import threading
import time
import winreg
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_NAME = "Aura Studio"
WINDOW_TITLE = "Aura Studio · 灯效工作台"
PREFERRED_PORT = 8787
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", BASE_DIR), "AuraStudio")
PROFILE_DIR = os.path.join(DATA_DIR, "profile")
LOG_PATH = os.path.join(DATA_DIR, "app.log")

# 浏览器内核看不到窗口时会话就结束，这个宽限用来熬过启动瞬间
STARTUP_GRACE = 9.0
NO_WINDOW_LIMIT = 7.0

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_psapi = ctypes.WinDLL("kernel32", use_last_error=True)

EXE_BROWSERS = ("msedge.exe", "chrome.exe", "brave.exe", "vivaldi.exe")


def log(msg):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (time.strftime("%H:%M:%S"), msg))
    except OSError:
        pass


# ---------------------------------------------------------------- 单实例
def acquire_single_instance():
    _kernel32.CreateMutexW.restype = wt.HANDLE
    handle = _kernel32.CreateMutexW(None, False, "Local\\AuraStudio_SingleInstance")
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle


def visible_windows():
    """[(hwnd, title, pid)]，只要可见且有标题的顶层窗口。"""
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def enum_proc(hwnd, _):
        if _user32.IsWindowVisible(hwnd):
            length = _user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                _user32.GetWindowTextW(hwnd, buf, length + 1)
                pid = wt.DWORD()
                _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                out.append((hwnd, buf.value, pid.value))
        return True

    _user32.EnumWindows(enum_proc, 0)
    return out


def process_exe(pid):
    """取进程可执行文件名，用来区分「我们的窗口」和恰好同名的其他程序。"""
    _kernel32.OpenProcess.restype = wt.HANDLE
    handle = _kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        size = wt.DWORD(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        if _kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        _kernel32.CloseHandle(handle)


def focus_existing():
    """已经开着一个窗口时，把那个窗口拉到前台，而不是再开一个。"""
    for hwnd, title, pid in visible_windows():
        if APP_NAME in title and process_exe(pid) in EXE_BROWSERS:
            _user32.ShowWindow(hwnd, 9)          # SW_RESTORE
            _user32.SetForegroundWindow(hwnd)
            return True
    return False


def descendant_pids(root_pid):
    """浏览器会把界面窗口放在自己或子进程上，这里连子进程一起算。"""
    TH32CS_SNAPPROCESS = 0x2

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wt.DWORD), ("cntUsage", wt.DWORD),
            ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
            ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
            ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260),
        ]

    snap = _kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    children = {}
    if snap and snap != wt.HANDLE(-1).value:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = _kernel32.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(entry))
        while ok:
            children.setdefault(entry.th32ParentProcessID, []).append(entry.th32ProcessID)
            ok = _kernel32.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(entry))
        _kernel32.CloseHandle(ctypes.c_void_p(snap))

    seen, stack = set(), [root_pid]
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        stack.extend(children.get(pid, []))
    return seen


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    page = b""
    icon = b""

    def _send(self, body, mime, code=200):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html", "/aura-studio.html"):
            self._send(self.page, "text/html; charset=utf-8")
        elif path in ("/favicon.ico", "/favicon.png"):
            self._send(self.icon, "image/png")
        else:
            self._send(b"not found", "text/plain; charset=utf-8", 404)

    def do_HEAD(self):
        self.do_GET()

    def log_message(self, *args):
        pass


def read_asset(name):
    path = os.path.join(BASE_DIR, name)
    with open(path, "rb") as f:
        return f.read()


def start_server():
    Handler.page = read_asset("aura-studio.html")
    try:
        Handler.icon = read_asset("_build/favicon.png")
    except OSError:
        Handler.icon = b""
    # 端口固定：浏览器的 localStorage 按「协议+主机+端口」隔离，
    # 端口一变，用户存的场景和预设就会看起来"消失"。
    srv = None
    for port in (PREFERRED_PORT, PREFERRED_PORT + 1, PREFERRED_PORT + 2, 0):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            if port != PREFERRED_PORT:
                log("端口 %d 被占用，改用 %d（本地存档会另起一份）" % (PREFERRED_PORT, srv.server_address[1]))
            break
        except OSError:
            continue
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


# ---------------------------------------------------------------- 浏览器
def find_browser():
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"),
    ]
    for root, key in keys:
        try:
            with winreg.OpenKey(root, key) as k:
                path = winreg.QueryValueEx(k, "")[0].strip('"')
            if path and os.path.isfile(path):
                return path
        except OSError:
            continue

    for path in (
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
    ):
        if path and os.path.isfile(path):
            return path
    return None


def launch_window(url):
    browser = find_browser()
    if not browser:
        log("找不到 Edge / Chrome，回退到系统默认浏览器")
        os.startfile(url)  # noqa: S606 - 本地固定地址
        return None

    os.makedirs(PROFILE_DIR, exist_ok=True)
    args = [
        browser,
        "--app=" + url,
        "--user-data-dir=" + PROFILE_DIR,
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate,MediaRouter,GlobalMediaControls",
        "--window-size=1660,1010",
        "--window-position=90,50",
    ]
    log("启动浏览器: %s" % browser)
    return subprocess.Popen(args, creationflags=0x08000000)  # CREATE_NO_WINDOW


def has_app_window(pids):
    if not pids:
        return True                     # 没拿到进程号就不做判断，别误杀
    for _, title, pid in visible_windows():
        if pid in pids and APP_NAME in title:
            return True
    return False


def wait_until_closed(proc, srv):
    """浏览器窗口消失即退出，避免留下看不见的后台进程。"""
    started = time.time()
    blind_since = None
    pids = descendant_pids(proc.pid) if proc is not None else set()
    while True:
        time.sleep(0.6)
        if proc is not None and proc.poll() is not None:
            log("浏览器进程已退出")
            return
        if time.time() - started < STARTUP_GRACE:
            continue
        if proc is None:
            return      # 交给系统浏览器时无法跟踪窗口，先不自杀
        if has_app_window(pids):
            blind_since = None
        else:
            if blind_since is None:
                blind_since = time.time()
            elif time.time() - blind_since > NO_WINDOW_LIMIT:
                log("窗口已关闭，退出")
                if proc.poll() is None:
                    try:
                        proc.terminate()
                    except OSError:
                        pass
                return


def main():
    mutex = acquire_single_instance()
    if mutex is None:
        if focus_existing():
            log("已有实例，聚焦窗口后退出")
        return

    if not os.path.exists(os.path.join(BASE_DIR, "aura-studio.html")):
        log("缺少 aura-studio.html")
        return

    srv, port = start_server()
    url = "http://127.0.0.1:%d/" % port
    log("服务已启动 %s" % url)

    proc = launch_window(url)
    try:
        wait_until_closed(proc, srv)
    finally:
        # 页面侧关窗时会自己同步 DELETE 释放灯效，这里再兜一次底
        try:
            req = ("DELETE /AuraSDK HTTP/1.1\r\nHost: 127.0.0.1:27339\r\n"
                   "Content-Length: 0\r\n\r\n").encode()
            with socket.create_connection(("127.0.0.1", 27339), timeout=3) as s:
                s.sendall(req)
        except OSError:
            pass
        srv.shutdown()
        log("已退出")


if __name__ == "__main__":
    main()
