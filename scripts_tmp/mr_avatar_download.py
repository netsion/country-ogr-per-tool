# -*- coding: utf-8 -*-
"""MR (Mauritania) avatar download: direct first, 28081 proxy fallback, og:image for article pages."""
import glob, json, os, re, sys, time, urllib.request, urllib.parse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = r'D:/ai-workspace/apec-osint-tool'
DIR = BASE + '/output/mr/2026-11-22'
TODO = BASE + '/output/_id_audit/mr_avatar_todo.json'
IMG_PROXY = 'http://10.11.203.60:28081/image?'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
      'Accept': 'image/avif,image/webp,image/*,*/*;q=0.8,text/html,*/*;q=0.5'}
PNG_SIG = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])

def fetch(url, timeout=40):
    url2 = urllib.parse.quote(url, safe=':/?#&=%+@,;$')
    req = urllib.request.Request(url2, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout)

def ext_of(data):
    head = data[:12]
    if head[:8] == PNG_SIG: return '.png'
    if head[:3] == bytes([0xFF, 0xD8, 0xFF]): return '.jpg'
    if head[:4] == b'RIFF' and data[8:12] == b'WEBP': return '.webp'
    if head[:6] in (b'GIF87a', b'GIF89a'): return '.gif'
    t = data[:400].lstrip().lower()
    if t.startswith(b'<?xml') and b'<svg' in t: return '.svg'
    if t.startswith(b'<svg'): return '.svg'
    return None

def write_item(it, rel):
    jf = f"{DIR}/{'persons' if it['kind'] == 'person' else 'orgs'}/{it['id']}.json"
    d = json.load(open(jf, encoding='utf-8'))
    d['profile']['local_path'] = rel
    d['profile']['minio_path'] = rel.replace('minio-store/', '', 1)
    open(jf, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')

def save(it, data):
    ext = ext_of(data)
    if not ext: return None
    bucket = 'popular-person-profile' if it['kind'] == 'person' else 'popular-org-profile'
    rel = f"minio-store/default/{bucket}/mr/{it['id']}{ext}"
    fp = BASE + '/' + rel
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, 'wb').write(data)
    write_item(it, rel)
    return rel

def main():
    items = json.load(open(TODO, encoding='utf-8'))
    stats = {'saved': 0, 'non_image': 0, 'no_og': 0, 'fail': 0}
    for it in items:
        src = it['source']
        if not src:
            stats['no_og'] += 1
            continue
        try:
            data = None; ctype = ''
            for u in (src, IMG_PROXY + urllib.parse.quote(src, safe='')):
                try:
                    r = fetch(u)
                    data = r.read()
                    ctype = (r.headers.get('Content-Type') or '').lower()
                    if data: break
                except Exception:
                    data = None
            if not data:
                stats['fail'] += 1
                print(f"fail {it['id']} unreachable")
                continue
            if ctype.startswith('image/'):
                rel = save(it, data)
                if rel:
                    stats['saved'] += 1
                    print(f"saved direct {it['id']} {len(data)//1024}KB")
                else:
                    stats['non_image'] += 1
                    print(f"non_image {it['id']}")
                continue
            html = data.decode('utf-8', 'ignore')
            m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I) or \
                re.search(r'content=["\']([^"\']+)["\'][^>]+property=["\']og:image', html, re.I) or \
                re.search(r'name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
            if not m:
                m = re.search(r'<img[^>]+(?:data-src|src)=["\'](https?://[^"\']+\.(?:jpg|jpeg|png|webp|gif))["\']', html, re.I)
            if not m:
                stats['no_og'] += 1
                print(f"no_og {it['id']} <- {src[:60]}")
                continue
            img = m.group(1).strip().replace(' ', '%20')
            if img.startswith('//'): img = 'https:' + img
            if img.startswith('/'): img = urllib.parse.urljoin(src, img)
            r2 = fetch(img)
            data = r2.read()
            rel = save(it, data)
            if rel:
                stats['saved'] += 1
                print(f"saved og {it['id']} {len(data)//1024}KB <- {img[:60]}")
            else:
                stats['non_image'] += 1
                print(f"non_image og {it['id']}")
        except Exception as e:
            stats['fail'] += 1
            print(f"fail {it['id']} {type(e).__name__} {str(e)[:50]}")
        time.sleep(0.3)
    print('DONE', json.dumps(stats))

if __name__ == '__main__':
    main()
