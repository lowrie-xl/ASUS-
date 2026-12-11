# -*- coding: utf-8 -*-
"""Aura Studio 本地启动器：托管页面 + 自动打开浏览器
为什么需要它：浏览器禁止 file:// 页面直连 127.0.0.1 的 Aura 服务，
用 http://127.0.0.1:8787 打开就能直接控制键盘。
"""
import http.server, socketserver, os, sys, threading, webbrowser, time

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8787


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=HERE, **kw)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def already_running():
    import socket
    s = socket.socket()
    s.settimeout(0.4)
    try:
        s.connect(('127.0.0.1', PORT))
        return True
    except OSError:
        return False
    finally:
        s.close()


def main():
    url = 'http://127.0.0.1:%d/aura-studio.html' % PORT
    if already_running():
        print('已在运行，直接打开页面…')
        webbrowser.open(url)
        return

    socketserver.TCPServer.allow_reuse_address = True
    try:
        httpd = socketserver.TCPServer(('127.0.0.1', PORT), Handler)
    except OSError as e:
        print('端口 %d 被占用: %s' % (PORT, e))
        input('按回车退出…')
        return

    print('Aura Studio 已启动 ->', url)
    print('关闭本窗口即停止服务。')
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == '__main__':
    main()
