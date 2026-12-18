"""分类和标签保留来源键。界面取用术语表和离线译名。"""
import json
import re
import sys
import threading
from functools import lru_cache
from pathlib import Path

from store import ROOT

DIR=ROOT/'taxonomy'
HAN=re.compile(r'[\u3400-\u9fff]')
LATIN=re.compile(r'[A-Za-z]')
SEG=re.compile(r'(?:[0-9]+[A-Za-z]|[A-Za-z])[A-Za-z0-9 &/_.+-]*')
LOCK=threading.RLock()
CURATED={}
for filename in ['terms.tsv','fonts.tsv','words.tsv','atlas.tsv','technical.tsv']:
    for line in (DIR/filename).read_text('utf8').splitlines():
        if line.strip():
            key,meaning=line.split('\t' if '\t' in line else ' ',1);CURATED[key.strip().casefold()]=meaning.strip()
for filename in ('ludots-terms.tsv','objaverse-terms.tsv'):
    for line in (DIR/filename).read_text('utf8').splitlines():
        key,meaning,*_ = line.split('\t')
        CURATED.setdefault(key,meaning)
DICT=DIR/'labels.zh.json'
LABELS=json.loads(DICT.read_text('utf8')) if DICT.exists() else {}
MODEL=None

def parts(raw):
    if not LATIN.search(raw) or re.search(r'[(（][^()（）]*[\u3400-\u9fff][^()（）]*[)）]',raw):return []
    if raw.casefold() in CURATED or not HAN.search(raw):return [raw]
    return [m.group().strip() for m in SEG.finditer(raw)]

def glossary(key):
    norm=key.casefold()
    if norm in CURATED:return CURATED[norm]
    if re.fullmatch(r'\d{4}s',norm):return norm[:-1]+'年代'
    section=re.fullmatch(r'\d+ (.+)',norm)
    if section and section[1] in CURATED:return CURATED[section[1]]
    tokens=norm.split('-')
    if len(tokens)>1 and all(t in CURATED for t in tokens):return ''.join(CURATED[t] for t in tokens)
    return None

def ensure(values,persist=False):
    return {raw:display(raw) for raw in values if raw}

@lru_cache(maxsize=16000)
def display(raw):
    keys=parts(raw)
    if not keys:return raw
    def fmt(key):
        value=glossary(key) or LABELS.get(key)
        if value:value=value.replace('▁','').replace('⁇','').strip()
        return key+'（'+value+'）' if value else key
    if keys==[raw]:return fmt(raw)
    return SEG.sub(lambda m:fmt(m.group().rstrip())+m.group()[len(m.group().rstrip()):],raw)

