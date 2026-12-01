"""Loopback static frontend and same-origin API proxy for the local demo candidate."""
import argparse,http.client,http.server,urllib.parse
from pathlib import Path

HOP={'connection','keep-alive','proxy-authenticate','proxy-authorization','te','trailers','transfer-encoding','upgrade'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--backend',required=True);p.add_argument('--port',type=int,default=5173);a=p.parse_args()
    root=a.root.resolve();upstream=urllib.parse.urlsplit(a.backend)
    if not (root/'index.html').is_file() or upstream.scheme!='http' or upstream.hostname!='127.0.0.1':raise ValueError('Expected built frontend and a loopback backend')
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(root),**kwargs)
        def list_directory(self,path):self.send_error(404);return None
        def log_message(self,format,*args):print(self.command,urllib.parse.urlsplit(self.path).path,flush=True)
        def proxy(self):
            length=int(self.headers.get('Content-Length','0'))
            if length<0 or length>3*1024*1024:self.send_error(413);return
            body=self.rfile.read(length) if length else None
            headers={k:v for k,v in self.headers.items() if k.lower() not in HOP|{'host','content-length'}}
            conn=http.client.HTTPConnection(upstream.hostname,upstream.port or 80,timeout=180)
            try:
                conn.request(self.command,self.path,body=body,headers=headers);response=conn.getresponse();data=response.read()
                self.send_response(response.status)
                for k,v in response.getheaders():
                    if k.lower() not in HOP|{'content-length'}:self.send_header(k,v)
                self.send_header('Content-Length',response.getheader('Content-Length',str(len(data))) if self.command=='HEAD' else str(len(data)));self.end_headers()
                if self.command!='HEAD':self.wfile.write(data)
            except (OSError,http.client.HTTPException):self.send_error(502,'Backend unavailable')
            finally:conn.close()
        def route(self):
            path=urllib.parse.urlsplit(self.path).path
            if path=='/health' or path.startswith('/api/'):return self.proxy()
            if self.command=='HEAD':return super().do_HEAD()
            if self.command=='GET':return super().do_GET()
            self.send_error(405)
        do_GET=do_HEAD=do_POST=do_PUT=do_PATCH=do_DELETE=do_OPTIONS=route
    http.server.ThreadingHTTPServer(('127.0.0.1',a.port),Handler).serve_forever()
if __name__=='__main__':main()
