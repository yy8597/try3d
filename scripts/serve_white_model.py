"""Serve the offline viewer and frozen snapshots on loopback only."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re


class ViewerHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        # Archive only explicit viewer image/geometry/benchmark exports, under the current version.
        match=re.fullmatch(r'/__archive/v(22|23)/(white-model\.png|white-model-metres\.obj|white-model-furnished-metres\.obj|bathroom-progressive\.png|bathroom-comparison\.png|bathroom-baked\.png|bathroom-modes-comparison\.png|bathroom-cutaway\.png|bathroom-enhanced\.png|bathroom-realtime-comparison\.png|bathroom-realtime-benchmark\.json)',self.path)
        if not match or self.headers.get('X-White-Model-Archive')!='local-viewer':
            self.send_error(403);return
        size=int(self.headers.get('Content-Length','0'))
        if not 0<size<=10_000_000:
            self.send_error(413);return
        folder='v22-white-model' if match[1]=='22' else 'v23-connected-partition'
        target=Path(self.directory)/'output'/folder/match[2]
        target.write_bytes(self.rfile.read(size))
        self.send_response(204);self.end_headers()

if __name__ == '__main__':
    root=Path(__file__).resolve().parents[1]
    print('三维白模：http://127.0.0.1:8765/viewer/',flush=True)
    ThreadingHTTPServer(('127.0.0.1',8765),partial(ViewerHandler,directory=str(root))).serve_forever()
