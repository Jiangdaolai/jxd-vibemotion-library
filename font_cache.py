"""预览字体通过发行包中的原始文件地址缓存，包含可变字轴。"""
import hashlib
import json
import re
import threading
from pathlib import Path
from urllib.request import urlopen, Request
from store import ROOT

CACHE=ROOT/'public/font-files'
META=json.loads((ROOT/'data/fonts.json').read_text('utf8'))
FILES={}
for row in META:
    js=ROOT/row['file']
    if js.is_file():
        for url in set(re.findall(r'https://fonts\.gstatic\.com/[^"\s]+?\.woff2',js.read_text('utf8'))):
            key=hashlib.sha256(url.encode()).hexdigest()[:24]
            FILES[key]=(url,ROOT/'public/fonts'/(row['key']+'.woff2') if url==row['media'] else None)
GUARD=threading.Lock()
LOCKS={}
def get(key):
    url,original=FILES[key]
    if original and original.is_file():return original
    with GUARD:lock=LOCKS.setdefault(key,threading.Lock())
    dest=CACHE/(key+'.woff2')
    with lock:
        if dest.is_file():return dest
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=12) as r:data=r.read(8000000)
        if data[:4]!=b'wOF2':raise ValueError('字体服务器没有返回字体')
        CACHE.mkdir(exist_ok=True);tmp=dest.with_suffix('.part');tmp.write_bytes(data);tmp.replace(dest)
    return dest
