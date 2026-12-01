"""Deutsch A1 Daily: loopback-only local study application."""
import argparse
import json
import re
import sys
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from database import DB_PATH
from study_storage import init_db, read_state, write_state, import_legacy
from voice_service import get_audio, voice_status, VOICES, RATES, SpeechUnavailable
from config import HOST, PORT as DEFAULT_PORT, ROOT, AUDIO_CACHE
from version import __version__

PORT = 8766
WEB_DIR = ROOT / 'web'


class Handler(SimpleHTTPRequestHandler):
    def log_request(self, code='-', size='-'):
        # Text-to-speech URLs may contain private drafts. Never log query strings.
        self.log_message('"%s %s" %s %s', self.command, urlsplit(self.path).path, str(code), str(size))

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "frame-ancestors 'none'; base-uri 'none'; object-src 'none'; connect-src 'self'; form-action 'self'")
        # Always revalidate local code; stale clients must not write new-schema state.
        if not self.path.startswith('/api/tts'):
            self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def send_json(self, status, value, download=False):
        body = json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        if download:
            self.send_header('Content-Disposition', 'attachment; filename="deutsch-a1-backup.json"')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def valid_host(self):
        host = self.headers.get('Host', '')
        return host in self.server.allowed_hosts

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ('/api/study-state', '/api/study-import'):
            return self.send_json(404, {'error': '接口不存在'})
        if not self.valid_host():
            return self.send_json(403, {'error': '请通过启动日志中的本机地址访问'})
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return self.send_json(403, {'error': '禁止跨站请求'})
        origin = self.headers.get('Origin')
        if origin and origin != 'http://' + self.headers.get('Host', ''):
            return self.send_json(403, {'error': '保存请求来源与当前网页不一致，请刷新页面'})
        if self.headers.get_content_type() != 'application/json':
            return self.send_json(415, {'error': '保存请求必须使用 JSON'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 2_000_000:
                raise ValueError('保存数据大小无效或超过2MB')
            payload = json.loads(self.rfile.read(size), parse_constant=lambda s: (_ for _ in ()).throw(ValueError('无效数值')))
            if payload.get('clientVersion') != 2:
                return self.send_json(426, {'error': '学习程序已升级，请先导出本页记录再刷新页面'})
            if path == '/api/study-import':
                return self.send_json(200, import_legacy(payload['state']))
            revision = payload['revision']
            if type(revision) is not int or revision < 0:
                raise ValueError('记录版本号无效')
            result = write_state(revision, payload['state'])
            if result is None:
                return self.send_json(409, {'error': '其他设备已有更新', **read_state()})
            return self.send_json(200, result)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            return self.send_json(400, {'error': str(exc) or '学习记录格式错误'})
        except Exception as exc:
            print('学习记录写入失败：', exc, flush=True)
            return self.send_json(500, {'error': 'SQLite 保存失败，请检查磁盘空间与程序日志；浏览器副本仍保留'})

    def do_GET(self):
        if not self.valid_host():
            return self.send_json(403, {'error': '访问地址无效'})
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return self.send_json(403, {'error': '禁止跨站请求'})
        url = urlsplit(self.path)
        if url.path in ('/api/study-state', '/api/study-export'):
            try:
                return self.send_json(200, read_state(), download=url.path.endswith('export'))
            except Exception as exc:
                print('学习记录读取失败：', exc, flush=True)
                return self.send_json(500, {'error': 'SQLite 读取失败，请检查程序日志'})
        if url.path == '/api/status':
            port = self.server.server_address[1]
            return self.send_json(200, {'port': port, 'localUrl': f'http://127.0.0.1:{port}/',
                'lanUrls': [],
                'voice': voice_status(), 'speechProvider': 'disabled', 'edition':'public-demo',
                'version': 2, 'appVersion': __version__, 'pwaEnabled': False})
        if url.path.startswith('/api/') and url.path != '/api/tts':
            return self.send_json(404, {'error': '接口不存在'})
        if url.path != '/api/tts':
            target = Path(self.translate_path(self.path)).resolve()
            if not target.is_relative_to(WEB_DIR.resolve()):
                return self.send_json(403, {'error': '禁止访问此文件'})
            return super().do_GET()
        params = parse_qs(url.query)
        text = params.get('text', [''])[0].strip()
        voice = params.get('voice', ['default'])[0]
        rate = params.get('rate', ['-15%'])[0]
        if not text or len(text) > 4000 or voice not in VOICES or rate not in RATES:
            return self.send_json(400, {'error': '语音文本为空、过长或语音设置无效'})
        try:
            data = get_audio(text, voice, rate)
        except Exception as exc:
            print(f'语音生成失败：{type(exc).__name__}: {exc}', flush=True)
            message = str(exc) if isinstance(exc, SpeechUnavailable) else '语音供应商未能返回音频，请检查独立适配器配置。'
            return self.send_json(503, {'error': message})
        start, end, status = 0, len(data) - 1, 200
        requested = self.headers.get('Range')
        if requested:
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', requested)
            try:
                if not match or not any(match.groups()):
                    raise ValueError()
                left, right = match.groups()
                if left:
                    start = int(left)
                    end = min(int(right), end) if right else end
                else:
                    suffix = int(right)
                    if suffix <= 0:
                        raise ValueError()
                    start = max(0, len(data) - suffix)
                if not 0 <= start <= end < len(data):
                    raise ValueError()
                status = 206
            except ValueError:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{len(data)}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
        chunk = data[start:end+1]
        self.send_response(status)
        self.send_header('Content-Type', 'audio/mpeg')
        self.send_header('Accept-Ranges', 'bytes')
        if status == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{len(data)}')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(chunk)))
        self.end_headers()
        try:
            self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_HEAD(self):
        if not self.valid_host():
            return self.send_error(403)
        if urlsplit(self.path).path.startswith('/api/'):
            return self.send_error(405)
        target = Path(self.translate_path(self.path)).resolve()
        if not target.is_relative_to(WEB_DIR.resolve()):
            return self.send_error(403)
        return super().do_HEAD()

    def list_directory(self, path):
        return self.send_error(404)


def create_server(host=HOST, port=PORT):
    if host not in ('127.0.0.1','localhost'):
        raise ValueError('公开版仅允许本机监听，不支持局域网或公网绑定')
    server = ThreadingHTTPServer((host, port), partial(Handler, directory=str(WEB_DIR)))
    actual_port = server.server_address[1]
    names = {'127.0.0.1', 'localhost'}
    server.allowed_hosts = {f'{name}:{actual_port}' for name in names}
    return server


def main():
    parser = argparse.ArgumentParser(description='Deutsch A1 Daily 公开技术候选版（非完整课程）')
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    parser.add_argument('--host', default=HOST, choices=('127.0.0.1','localhost'))
    parser.add_argument('--port', type=int, default=DEFAULT_PORT)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--init-db', action='store_true', help='创建空白数据库结构后退出；已有学习记录保留')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('port must be between 0 and 65535')
    init_db()
    if args.init_db:
        return 0
    if not (WEB_DIR / 'index.html').is_file():
        raise FileNotFoundError('找不到 web/index.html，请打开完整的原项目。')
    try:
        server = create_server(args.host, args.port)
    except OSError as exc:
        print(f'端口 {args.port} 无法使用：{exc}。请先停止旧的运行实例。', flush=True)
        return 1
    port = server.server_address[1]
    url = f'http://127.0.0.1:{port}/'
    print(f'Deutsch A1 Daily v{__version__} 公开技术候选版（1主题，语音默认关闭）', flush=True)
    print(f'电脑访问地址：{url}', flush=True)
    print(f'监听地址：{args.host}；端口：{port}', flush=True)
    print(f'数据库位置：{DB_PATH}', flush=True)
    print(f'语音服务：{voice_status()}；MP3 缓存：{AUDIO_CACHE}', flush=True)
    print('仅允许本机访问；不支持手机局域网连接或公网托管。', flush=True)
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
        sys.stderr.reconfigure(encoding='utf-8', errors='backslashreplace')
    raise SystemExit(main())
