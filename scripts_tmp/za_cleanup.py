# -*- coding: utf-8 -*-
"""SN (Senegal) final cleanup per dataset-finalization-sop.md.
Modes: fix | ghost | kp | skeleton | avatar | all
Notes: NO new skeletons (Plan A); existing skeletons downgraded.
"""
import glob, json, os, re, sys, time, urllib.request, urllib.parse
from collections import Counter, defaultdict
sys.path.insert(0, r'D:/ai-workspace/apec-osint-tool/scripts_tmp')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from id_integrity_audit2 import BASE, match, sig
DIR = BASE + '/output/za/2026-12-18'
MODE = sys.argv[1] if len(sys.argv) > 1 else 'all'

def save(p, obj):
    payload = json.dumps(obj, ensure_ascii=False, indent=2) + '\n'
    tmp = p + '.tmp'
    for _ in range(6):
        try:
            with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(payload)
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.5)
    with open(p, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(payload)

def all_files():
    out = []
    for sub in ('persons', 'orgs'):
        for f in glob.glob(DIR + f'/{sub}/*.json'):
            if os.path.basename(f).startswith('_'):
                continue
            out.append((f, sub))
    return out

def phase1():
    stats = Counter()
    for f, sub in all_files():
        d = json.load(open(f, encoding='utf-8'))
        dirty = False
        kind = 'person' if d.get('person_id') else 'org'
        for arr in ('work_experience', 'person_relationships', 'family_members', 'key_people', 'education'):
            for x in d.get(arr) or []:
                if not isinstance(x, dict): continue
                for e in ('org_id_note', 'source_note', 'degree_note'):
                    if e in x:
                        val = x.pop(e)
                        if e == 'org_id_note' and arr == 'work_experience' and not x.get('note'):
                            x['note'] = val
                        elif e == 'source_note' and not x.get('note'):
                            x['note'] = val
                        elif arr == 'education' and e == 'degree_note' and not x.get('note'):
                            x['note'] = val
                        dirty = True; stats['extra_field'] += 1
                # PS-specific: work_experience.country -> fold into note
                if 'country' in x:
                    cval = x.pop('country')
                    if cval:
                        x['note'] = ((x.get('note') or '') + ('；' if x.get('note') else '') + f"地点：{cval}").strip('；')
                    dirty = True; stats['country_folded'] += 1
                # CR-specific schema alignments
                if arr in ('person_relationships', 'family_members'):
                    if 'note' in x:
                        val = x.pop('note')
                        if val:
                            prev = x.get('notes')
                            x['notes'] = (prev + '；' + val) if prev else val
                        dirty = True; stats['rel_note_to_notes'] += 1
                if arr == 'key_people' and 'notes' in x:
                    val = x.pop('notes')
                    if val:
                        x['description'] = ((x.get('description') or '') + ('；' if x.get('description') else '') + str(val)).strip('；')
                    dirty = True; stats['kp_notes_folded'] += 1
                if arr == 'work_experience' and 'description_note' in x:
                    val = x.pop('description_note')
                    if val:
                        x['note'] = ((x.get('note') or '') + ('；' if x.get('note') else '') + str(val)).strip('；')
                    dirty = True; stats['we_desc_note'] += 1
                if arr == 'education':
                    moved = []
                    for e in ('start_date_note', 'end_date_note', 'org_id_note'):
                        if e in x:
                            val = x.pop(e)
                            if val: moved.append(str(val))
                            dirty = True; stats['edu_note_folded'] += 1
                    if 'org_id' in x:
                        v = x.pop('org_id')
                        if v: moved.append(f"关联机构ID：{v}")
                        dirty = True; stats['edu_org_id_folded'] += 1
                    if moved:
                        x['note'] = ((x.get('note') or '') + ('；' if x.get('note') else '') + '；'.join(moved)).strip('；')
        if kind == 'person':
            for k in ('importance_level', 'importance_reason'):
                if k in d:
                    d.pop(k); dirty = True; stats['person_top_extra'] += 1
            if 'military_rank_note' in d:
                val = d.pop('military_rank_note')
                if val:
                    cm = d.setdefault('collection_meta', {})
                    prev = (cm.get('notes') or '')
                    cm['notes'] = (prev + ('；' if prev else '') + '军衔备注：' + val).strip('；')
                dirty = True; stats['military_rank_note_archived'] += 1
            extras = [k for k in list(d.keys()) if k.endswith('_note')]
            if extras:
                cmx = d.setdefault('collection_meta', {})
                for k2 in extras:
                    val2 = d.pop(k2)
                    if val2:
                        prev2 = (cmx.get('notes') or '')
                        cmx['notes'] = (prev2 + ('；' if prev2 else '') + k2.replace('_note', '') + '备注：' + str(val2)).strip('；')
                dirty = True; stats['top_note_archived'] += 1
            cs = d.pop('completeness_score', None)
            if cs is not None:
                cm2 = d.setdefault('collection_meta', {})
                if not cm2.get('completeness_score'):
                    cm2['completeness_score'] = cs
                dirty = True; stats['completeness_score_moved'] += 1
        if kind == 'org':
            desc = d.pop('description', None); brief = d.pop('brief', None)
            if desc is not None or brief is not None:
                dirty = True; stats['org_top_extra'] += 1
                if not d.get('core_business'):
                    d['core_business'] = desc or brief
        for x in d.get('key_people') or []:
            if not isinstance(x, dict): continue
            if 'person_name' in x:
                pn = x.pop('person_name')
                if not x.get('name'): x['name'] = pn
                dirty = True; stats['kp_person_name'] += 1
            for k in ('source', 'wikidata_qid'):
                if k in x: x.pop(k); dirty = True; stats['kp_extra'] += 1
        for arr, field in (('work_experience','org_id'),('person_relationships','person_id'),('family_members','person_id'),('key_people','person_id'),('related_entities','org_id')):
            for x in d.get(arr) or []:
                if isinstance(x, dict) and x.get(field) == '':
                    x[field] = None; dirty = True; stats['empty_str_id'] += 1
        for s in d.get('social_accounts') or []:
            if not isinstance(s, dict): continue
            p = (s.get('platform') or '').lower()
            if p == 'twitter_x':
                s['platform'] = 'twitter'; dirty = True; stats['twitter_x'] += 1
        if dirty: save(f, d)
    print('PHASE1', json.dumps(dict(stats), ensure_ascii=False))

def build_maps():
    per = {}; org = {}
    reg = json.load(open(DIR + '/id_registry.json', encoding='utf-8'))
    reg_per_ids = set()
    for e in reg.get('person_registry') or []:
        if isinstance(e, dict) and e.get('person_id'):
            reg_per_ids.add(e['person_id'])
    reg_org_ids = set()
    for e in reg.get('registry') or []:
        if isinstance(e, dict) and e.get('org_id'):
            reg_org_ids.add(e['org_id'])
    for f, sub in all_files():
        d = json.load(open(f, encoding='utf-8'))
        if sub == 'persons':
            pid = d.get('person_id')
            if not pid: continue
            vals = [d.get('name'), d.get('name_zh'), d.get('name_en')] + list(d.get('aliases') or [])
            c = set(); t = []
            for v in vals:
                if isinstance(v, str) and v.strip():
                    a, b = sig(v); c |= a; t += b
            per[pid] = (c, t)
        else:
            oid = d.get('org_id')
            if not oid: continue
            bi = d.get('basic_info') or {}
            vals = [bi.get('name_zh'), bi.get('name_en'), bi.get('name_original')] + list(bi.get('aliases') or [])
            c = set(); t = []
            for v in vals:
                if isinstance(v, str) and v.strip():
                    a, b = sig(v); c |= a; t += b
            org[oid] = (c, t)
    return per, org, reg_per_ids, reg_org_ids

def nm(x):
    for k in ('organization', 'org_name', 'person_name', 'name'):
        v = x.get(k)
        if isinstance(v, str) and v.strip(): return v.strip()
    return ''

def phase4():
    per, org, reg_per_ids, reg_org_ids = build_maps()
    stats = Counter()
    for f, sub in all_files():
        d = json.load(open(f, encoding='utf-8'))
        dirty = False
        if sub == 'persons':
            arrs = [('work_experience', 'org_id', org, reg_org_ids), ('person_relationships', 'person_id', per, reg_per_ids), ('family_members', 'person_id', per, reg_per_ids)]
        else:
            arrs = [('key_people', 'person_id', per, reg_per_ids), ('related_entities', 'org_id', org, reg_org_ids)]
        for arr, field, mp, regids in arrs:
            for x in d.get(arr) or []:
                if not isinstance(x, dict): continue
                v = x.get(field); ref = nm(x)
                if not isinstance(v, str) or not v: continue
                if v not in mp and v not in regids:
                    x[field] = None; dirty = True; stats['ghost_nulled'] += 1
                    continue
                if v in mp and ref:
                    c, t = mp[v]
                    if not match(sig(ref), (c, t)):
                        x[field] = None; dirty = True; stats['wrong_nulled'] += 1
        if dirty: save(f, d)
    print('PHASE4', json.dumps(dict(stats), ensure_ascii=False))

def phase_kp():
    """Link unlinked key_people to existing person profiles by name. No skeleton creation (Plan A)."""
    name2pid = defaultdict(set)
    for f, sub in all_files():
        if sub != 'persons': continue
        d = json.load(open(f, encoding='utf-8')); pid = d.get('person_id')
        if not pid: continue
        vals = [d.get('name'), d.get('name_zh'), d.get('name_en')] + list(d.get('aliases') or [])
        for v in vals:
            if isinstance(v, str) and v.strip(): name2pid[v.strip()].add(pid)
    def parse_name(s):
        m = re.match(r'^(.*?)\s*[（(](.*)[）)]\s*$', s or '')
        if m: return m.group(1).strip(), m.group(2).strip()
        if re.search(r'[\u4e00-\u9fff]', s or ''): return s.strip(), None
        return None, s.strip()
    linked = 0; ambiguous = 0; unmatched = 0
    for f, sub in all_files():
        if sub != 'orgs': continue
        d = json.load(open(f, encoding='utf-8')); dirty = False
        for x in d.get('key_people') or []:
            if not isinstance(x, dict) or (x.get('person_id') or '').strip(): continue
            nmv = (x.get('name') or x.get('name_en') or '').strip()
            if not nmv: continue
            zh, en = parse_name(nmv)
            cands = set(name2pid.get(nmv, set()))
            if not cands and zh: cands |= set(name2pid.get(zh, set()))
            if not cands and en: cands |= set(name2pid.get(en, set()))
            if len(cands) == 1:
                x['person_id'] = next(iter(cands)); linked += 1; dirty = True
            elif len(cands) > 1:
                ambiguous += 1
            else:
                unmatched += 1
        if dirty: save(f, d)
    print('KP', json.dumps({'linked': linked, 'ambiguous': ambiguous, 'unmatched_left_null': unmatched}))

def phase_skeleton():
    skel_ids = []
    for f, sub in all_files():
        if sub != 'persons': continue
        d = json.load(open(f, encoding='utf-8'))
        cm = d.get('collection_meta') or {}
        if '骨架' in (cm.get('notes') or '') and d.get('person_id'):
            skel_ids.append((d['person_id'], f))
    if not skel_ids:
        print('SKELETON', json.dumps({'found': 0}))
        return
    idset = {p for p, _ in skel_ids}
    nulled = Counter()
    for f, sub in all_files():
        d = json.load(open(f, encoding='utf-8'))
        dirty = False
        if sub == 'persons':
            arrs = [('work_experience', 'org_id'), ('person_relationships', 'person_id'), ('family_members', 'person_id')]
        else:
            arrs = [('key_people', 'person_id'), ('related_entities', 'org_id')]
        for arr, field in arrs:
            for x in d.get(arr) or []:
                if isinstance(x, dict) and (x.get(field) in idset):
                    x[field] = None; dirty = True; nulled[arr] += 1
        if dirty: save(f, d)
    os.makedirs(BASE + '/output/_id_audit/skeleton_downgrade_backup/za', exist_ok=True)
    for pid, f in skel_ids:
        os.replace(f, BASE + f'/output/_id_audit/skeleton_downgrade_backup/za/{pid}.json')
    reg = json.load(open(DIR + '/id_registry.json', encoding='utf-8'))
    dep = reg.setdefault('deprecated', [])
    moved = 0
    lst = reg.get('person_registry') or []
    kept = []
    for e in lst:
        if isinstance(e, dict) and e.get('person_id') in idset:
            e2 = dict(e); e2['status'] = 'deprecated_skeleton'
            dep.append(e2); moved += 1
        else:
            kept.append(e)
    reg['person_registry'] = kept
    save(DIR + '/id_registry.json', reg)
    print('SKELETON', json.dumps({'found': len(skel_ids), 'nulled': dict(nulled), 'registry_deprecated': moved}))

def phase_avatar():
    stats = Counter()
    IMG_PROXY = 'http://10.11.203.60:28081/image?'
    UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'}
    PNG_SIG = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])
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
    def fetch(url, timeout=40):
        url2 = urllib.parse.quote(url, safe=':/?#&=%+@,;$')
        req = urllib.request.Request(url2, headers=UA)
        return urllib.request.urlopen(req, timeout=timeout)
    def save(it, data):
        ext = ext_of(data)
        if not ext: return None
        bucket = 'popular-person-profile' if it['kind'] == 'person' else 'popular-org-profile'
        rel = f"minio-store/default/{bucket}/za/{it['id']}{ext}"
        fp = BASE + '/' + rel
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, 'wb') as fh:
            fh.write(data)
        jf = f"{DIR}/{'persons' if it['kind'] == 'person' else 'orgs'}/{it['id']}.json"
        d = json.load(open(jf, encoding='utf-8'))
        d['profile']['local_path'] = rel
        d['profile']['minio_path'] = rel.replace('minio-store/', '', 1)
        save(jf, d)
        return rel
    for f, sub in all_files():
        d = json.load(open(f, encoding='utf-8'))
        oid = d.get('person_id') or d.get('org_id')
        kind = 'person' if '-PERSON-' in (oid or '') else 'org'
        it = {'id': oid, 'kind': kind}
        pr = d.get('profile')
        if not pr: continue
        src = pr.get('source_url'); lp = pr.get('local_path')
        if lp and not os.path.exists(BASE + '/' + lp):
            pr['local_path'] = None; pr['minio_path'] = None
            stats['dead_path_nulled'] += 1
            save(f, d)
            lp = None
        if lp and os.path.exists(BASE + '/' + lp):
            stats['already_ok'] += 1
            continue
        if not src:
            stats['no_source'] += 1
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
            if data and ctype.startswith('image/'):
                rel = save(it, data)
                if rel:
                    stats['downloaded'] += 1
                    continue
                stats['non_image_response'] += 1
                continue
            if data:
                html = data.decode('utf-8', 'ignore')
                m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I) or \
                    re.search(r'content=["\']([^"\']+)["\'][^>]+property=["\']og:image', html, re.I) or \
                    re.search(r'name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
                if m:
                    img = m.group(1).strip().replace(' ', '%20')
                    if img.startswith('//'): img = 'https:' + img
                    if img.startswith('/'): img = urllib.parse.urljoin(src, img)
                    r2 = fetch(img)
                    data = r2.read()
                    rel = save(it, data)
                    if rel:
                        stats['downloaded_og'] += 1
                        continue
            stats['download_failed'] += 1
        except Exception:
            stats['download_failed'] += 1
    print('AVATAR', json.dumps(dict(stats), ensure_ascii=False))

if __name__ == '__main__':
    if MODE in ('all', 'fix'): phase1()
    if MODE in ('all', 'ghost'): phase4()
    if MODE in ('all', 'kp'): phase_kp()
    if MODE in ('all', 'skeleton'): phase_skeleton()
    if MODE in ('all', 'avatar'): phase_avatar()
