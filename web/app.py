"""
Web后端服务 - 使用Python内置HTTP服务器
Web Backend Service using built-in HTTP server
"""

import json
import os
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading

# 添加父目录到路径
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from price_scraper.models import Platform
from price_scraper.scraper import scrape_all_platforms, generate_sample_data


class RequestHandler(BaseHTTPRequestHandler):
    """HTTP请求处理器"""

    def do_GET(self):
        """处理GET请求"""
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == '/' or path == '/index.html':
            self.serve_index()
        elif path == '/api/sample':
            self.api_sample(query)
        elif path == '/api/search':
            self.send_error(405, "Use POST for /api/search")
        else:
            self.send_error(404, "Not Found")

    def do_POST(self):
        """处理POST请求"""
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/search':
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            data = json.loads(body)
            self.api_search(data)
        else:
            self.send_error(404, "Not Found")

    def serve_index(self):
        """服务index.html"""
        index_path = Path(__file__).parent / 'templates' / 'index.html'
        if index_path.exists():
            with open(index_path, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_error(404, "index.html not found")

    def api_sample(self, query):
        """示例数据API"""
        keyword = query.get('keyword', ['iPhone 15'])[0]
        result = generate_sample_data(keyword)
        result.deduplicate()
        result.sort_by_price()

        response = result.to_dict()
        response_text = json.dumps(response, ensure_ascii=False)

        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(response_text.encode('utf-8'))

    def api_search(self, data):
        """搜索API"""
        keyword = data.get('keyword', '')
        platforms = data.get('platforms', ['jd', 'taobao', 'pinduoduo'])
        pages = data.get('pages', 2)

        if not keyword:
            self.send_json({'error': '关键词不能为空'}, 400)
            return

        platform_list = [Platform(p) for p in platforms if p in ['jd', 'taobao', 'pinduoduo']]

        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                scrape_all_platforms(keyword, pages=pages, platforms=platform_list)
            )
            loop.close()

            result.deduplicate()
            result.sort_by_price()

            self.send_json(result.to_dict())

        except Exception as e:
            self.send_json({'error': str(e)}, 500)

    def send_json(self, data, code=200):
        """发送JSON响应"""
        response_text = json.dumps(data, ensure_ascii=False)
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(response_text.encode('utf-8'))

    def log_message(self, format, *args):
        """自定义日志格式"""
        print(f"[{self.log_date_time_string()}] {format % args}")


def run_server(port=5000):
    """启动服务器"""
    server = HTTPServer(('0.0.0.0', port), RequestHandler)
    print(f"""
╔═══════════════════════════════════════════════════════════╗
║     电商价格采集工具 - Web 服务                            ║
║     访问地址: http://127.0.0.1:{port}                        ║
║     按 Ctrl+C 停止服务                                     ║
╚═══════════════════════════════════════════════════════════╝
    """)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
        server.shutdown()


if __name__ == '__main__':
    run_server()
