# -*- coding: utf-8 -*-
"""SY avatar slow-paced retry (run when network is up). Reads cr_avatar_final_missing.json (round-2 remainder)."""
import urllib.request, urllib.parse, json, os, sys, time, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = r'D:/ai-workspace/apec-osint-tool'
DIR = BASE + '/output/cr/2026-12-09'
items = json.load(open(BASE + '/output/_id_audit/cr_avatar_final_missing.json', encoding='utf-8'))
PNG = bytes([0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A])
UA = {'User-Agent': 'CRDatasetCleanup/1.0 (contact: dataset-team)'}
def fetch(url, timeout=35):
    url2 = urllib.parse.quote(url, safe=':/?#&=%+@,;$')
    req = urllib.request.Request(url2, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout)
def ext_of(d):
    h = d[:12]
    if h[:8] == PNG: return '.png'
    if h[:3] == bytes([0xFF,0xD8,0xFF]): return '.jpg'
    if h[:4] == b'RIFF' and d[8:12] == b'WEBP': return '.webp'
    if h[:6] in (b'GIF87a', b'GIF89a'): return '.gif'
    t = d[:400].lstrip().lower()
    if t.startswith(b'<?xml') and b'<svg' in t: return '.svg'
    if t.startswith(b'<svg'): return '.svg'
    return None
def save(it, data):
    ext = ext_of(data)
    if not ext: return None
    bucket = 'popular-person-profile' if it['kind'] == 'person' else 'popular-org-profile'
    rel = f"minio-store/default/{bucket}/sy/{it['id']}{ext}"
    fp = BASE + '/' + rel
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, 'wb').write(data)
    jf = f"{DIR}/{'persons' if it['kind']=='person' else 'orgs'}/{it['id']}.json"
    dd = json.load(open(jf, encoding='utf-8'))
    dd['profile']['local_path'] = rel
    dd['profile']['minio_path'] = rel.replace('minio-store/', '', 1)
    open(jf, 'w', encoding='utf-8', newline='\n').write(json.dumps(dd, ensure_ascii=False, indent=2) + chr(10))
    return rel
ok = og = fail = 0
for it in items:
    if any(os.path.exists(BASE + f"/minio-store/default/{'popular-person-profile' if it['kind']=='person' else 'popular-org-profile'}/sy/{it['id']}{e}") for e in ('.png','.jpg','.webp','.gif','.svg')):
        ok += 1
        continue
    src = it['source']
    got = False
    for attempt in range(2):
        try:
            r = fetch(src)
            d = r.read()
            ct = (r.headers.get('Content-Type') or '').lower()
            if ct.startswith('image/'):
                if save(it, d): ok += 1; got = True
                else: fail += 1; got = True
                break
            html = d.decode('utf-8', 'ignore')
            m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I) or \
                re.search(r'content=["\']([^"\']+)["\'][^>]+property=["\']og:image', html, re.I)
            if m:
                img = m.group(1).strip().replace(' ', '%20')
                if img.startswith('//'): img = 'https:' + img
                if img.startswith('/'): img = urllib.parse.urljoin(src, img)
                d2 = fetch(img).read()
                if save(it, d2): og += 1; got = True
                break
            if 'wikipedia.org' in src:
                fm = re.search(r'src=["\'](//upload\.wikimedia\.org/wikipedia/[^"\']+\.(?:jpg|jpeg|png|svg|gif))', html, re.I)
                if fm:
                    d2 = fetch('https:' + fm.group(1)).read()
                    if save(it, d2): og += 1; got = True
                    break
            if attempt == 1:
                fail += 1
                print('no_img', it['id'], src[:50], flush=True)
            break
        except Exception as e:
            if attempt == 1:
                fail += 1
                print('fail', it['id'], type(e).__name__, str(e)[:40], flush=True)
            else:
                time.sleep(20)
    time.sleep(16)
print(f'DONE saved={ok} og={og} fail={fail}', flush=True)
