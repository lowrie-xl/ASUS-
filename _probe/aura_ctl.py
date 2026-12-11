# -*- coding: utf-8 -*-
"""Aura REST 控制层：接管 / 枚举 / 逐键上色 / 释放"""
import json, time, socket, re

HOST, PORT = '127.0.0.1', 27339
BASE = 'http://%s:%d/AuraSDK' % (HOST, PORT)


class AuraError(Exception):
    pass


def _req(path, method='GET', body=None, timeout=8):
    """直连 LightingService 的 HTTP 接口（不用 Connection: close，否则被 RST）"""
    payload = b'' if body is None else json.dumps(body).encode('utf-8')
    head = ('%s /AuraSDK%s HTTP/1.1\r\nHost: %s:%d\r\nUser-Agent: aura-studio/1.0\r\n'
            'Accept: */*\r\n' % (method, path, HOST, PORT)).encode()
    if payload:
        head += b'Content-Type: application/json\r\n'
    head += ('Content-Length: %d\r\n\r\n' % len(payload)).encode()

    try:
        s = socket.create_connection((HOST, PORT), timeout=timeout)
    except OSError as e:
        raise AuraError('连不上 LightingService（服务没运行？）: %s' % e)
    s.settimeout(timeout)
    try:
        s.sendall(head + payload)
        data = b''
        need = None
        while True:
            c = s.recv(65536)
            if not c:
                break
            data += c
            if b'\r\n\r\n' in data:
                hd, _, rest = data.partition(b'\r\n\r\n')
                if need is None:
                    m = re.search(rb'Content-Length:\s*(\d+)', hd)
                    need = int(m.group(1)) if m else 0
                if len(rest) >= need:
                    break
    finally:
        s.close()

    _, _, body_raw = data.partition(b'\r\n\r\n')
    txt = body_raw.decode('utf-8', 'ignore').strip()
    if not txt:
        raise AuraError('空响应（%s %s）' % (method, path))
    try:
        return json.loads(txt)
    except ValueError:
        raise AuraError('返回不是 JSON: %r' % txt[:200])


def init(category='SDK'):
    r = _req('', 'POST', {'category': category})
    res = r.get('result')
    # 13 = 类别已定义（已在接管状态），同样可用
    return res if res in ('0', '13') else res


def release():
    # 释放较慢，给足超时
    try:
        return _req('', 'DELETE', timeout=25).get('result')
    except AuraError:
        return None


def devices():
    r = _req('/AuraDevice')
    if r.get('result') != '0':
        raise AuraError('设备枚举失败 result=%s（未接管？）' % r.get('result'))
    return {k: v for k, v in r.items() if k != 'result'}


def layout(device='Keyboard'):
    r = _req('/%s/layout' % device)
    if r.get('result') != '0':
        raise AuraError('布局读取失败 result=%s' % r.get('result'))
    out = {}
    for name, v in r.items():
        if name == 'result':
            continue
        out[name] = (int(v['x']), int(v['y']))
    return out


def _bgr(r, g, b):
    return str((int(b) << 16) | (int(g) << 8) | int(r))


def set_all(rgb, device='Keyboard', apply=True):
    payload = {'data': [{'device': device, 'range': 'all',
                         'color': _bgr(*rgb), 'apply': 'true' if apply else 'false'}]}
    return _req('/AuraDevice', 'PUT', payload).get('result')


def set_keys(items, device='Keyboard', apply=True):
    """items: [(x, y, (r,g,b)), ...] —— 一次 PUT 批量下发"""
    data = []
    for x, y, rgb in items:
        data.append({'device': device, 'range': 'custom',
                     'x': str(x), 'y': str(y),
                     'color': _bgr(*rgb), 'apply': 'false'})
    if apply:
        data.append({'device': device, 'apply': 'true'})
    r = _req('/AuraDevice', 'PUT', {'data': data}, timeout=15)
    return r.get('result')


def state():
    try:
        return _req('/AuraDevice', timeout=3).get('result')
    except AuraError:
        return 'err'
