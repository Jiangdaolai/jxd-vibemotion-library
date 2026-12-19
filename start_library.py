import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
import hashlib
from store import ROOT, CATALOG_VERSION
from updates import revision

REVISION = revision()

def ready(port):
    base=f'http://127.0.0.1:{port}'
    try:
        with urllib.request.urlopen(base+'/api/edition',timeout=1) as response:
            info=json.load(response)
            return (info.get('instance')==hashlib.sha256(str(ROOT).encode()).hexdigest()
                    and info.get('catalogVersion')==CATALOG_VERSION
                    and info.get('revision')==REVISION)
    except (OSError,ValueError,AttributeError,TypeError):return False

def start():
    for port in range(4398,4408):
        if ready(port):
            return f'http://127.0.0.1:{port}'
        with socket.socket() as sock:
            if sock.connect_ex(('127.0.0.1',port))==0:
                continue
        folder=ROOT/'runtime/local';folder.mkdir(exist_ok=True,parents=True)
        with (folder/'server.out').open('a',encoding='utf8') as output,(folder/'server.err').open('a',encoding='utf8') as error:
            proc=subprocess.Popen([sys.executable,'-X','utf8',str(ROOT/'server.py'),'--port',str(port)],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=output,stderr=error,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        for _ in range(300):
            if ready(port):
                return f'http://127.0.0.1:{port}'
            if proc.poll() is not None:
                break
            time.sleep(.2)
        sys.exit("启动失败，请检查 runtime/local/server.err 后重试。")
    sys.exit('本地服务未启动，请查看 runtime/local/server.err。')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--no-browser',action='store_true',help='启动网站并打印地址')
    args=parser.parse_args()
    url=start()
    print(url)
    if not args.no_browser:
        webbrowser.open(url)
