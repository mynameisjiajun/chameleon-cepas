#!/usr/bin/env python3
"""
CEPAS Web UI Server — serves the web page and proxies API calls
to the Chameleon Ultra at 192.168.16.1
"""
import http.server
import urllib.request
import os, sys

CHAMELEON_HOST = 'http://192.168.16.1'
PORT = 8080
DIR = os.path.dirname(os.path.abspath(__file__))

class ProxyHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIR, **kwargs)

    def do_POST(self):
        if self.path.startswith('/api/'):
            self.proxy_to_chameleon()
        else:
            self.send_error(404)

    def do_GET(self):
        if self.path == '/' or self.path == '':
            self.path = '/cepas-web.html'
        super().do_GET()

    def proxy_to_chameleon(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length) if length > 0 else b''
            
            req = urllib.request.Request(
                CHAMELEON_HOST + self.path,
                data=body,
                method='POST',
                headers={'Content-Type': 'application/octet-stream'}
            )
            resp = urllib.request.urlopen(req, timeout=15)
            data = resp.read()
            
            self.send_response(resp.status)
            self.send_header('Content-Type', 'application/octet-stream')
            self.send_header('Content-Length', len(data))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self.send_response(502)
            self.send_header('Content-Type', 'text/plain')
            msg = str(e).encode()
            self.send_header('Content-Length', len(msg))
            self.end_headers()
            self.wfile.write(msg)

    def log_message(self, format, *args):
        if '/api/' in str(args[0]):
            print(f"  → {args[0]}")

if __name__ == '__main__':
    print(f"CEPAS Card Manager")
    print(f"Open: http://localhost:{PORT}")
    print(f"Proxying API to {CHAMELEON_HOST}")
    print()
    server = http.server.HTTPServer(('', PORT), ProxyHandler)
    import webbrowser
    webbrowser.open(f'http://localhost:{PORT}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
