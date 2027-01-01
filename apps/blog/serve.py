"""Serve only Fieldnotes and its per-person refresh endpoint on loopback."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from paths import BLOG, CACHE, PAGE, PEOPLE
from feeds import collect, hosts, people

ADDRESS = '127.0.0.1:8765'
PAGES = {
    '/': PAGE,
    '/index.html': PAGE,
    '/library.html': PAGE,
    '/library/index.html': PAGE,
    '/blog/': BLOG / 'index.html',
    '/blog/index.html': BLOG / 'index.html',
    '/blog/library.json': BLOG / 'library.json',
    '/blog/people-updates.json': BLOG / 'people-updates.json',
}


class Library(BaseHTTPRequestHandler):
    def send(self, body, mime):
        self.send_response(200)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        page = PAGES.get(self.path)
        if self.headers.get('Host') != ADDRESS or not page or not page.is_file():
            return self.send_error(404)
        self.send(page.read_bytes(), 'application/json' if page.suffix == '.json' else 'text/html')

    def do_POST(self):
        if (self.path != '/refresh' or self.headers.get('Host') != ADDRESS or
                self.headers.get('Origin') != 'http://' + ADDRESS or
                self.headers.get('Content-Type') != 'text/plain'):
            return self.send_error(403)
        size = int(self.headers.get('Content-Length', '0'))
        if not 0 < size <= 256:
            return self.send_error(400)
        name = self.rfile.read(size).decode('utf-8', 'replace')
        sources = {n: links for _, n, _, links in people(PEOPLE) if n == name}
        if not sources:
            return self.send_error(404)
        channels = hosts()
        profile = collect(sources, True, channels)[name]
        cache = json.loads(CACHE.read_text())
        urls = set(channels.values()) | {u for label,u in sources[name] if label.startswith('Feed · ')}
        profile['total'] = len(urls)
        profile['ok'] = sum(not cache[u].get('failed') for u in urls)
        self.send(json.dumps(profile).encode(), 'application/json')


if __name__ == '__main__':
    HTTPServer(('127.0.0.1',8765), Library).serve_forever()
