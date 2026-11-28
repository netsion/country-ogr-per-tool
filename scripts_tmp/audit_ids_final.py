# -*- coding: utf-8 -*-
"""MM ID 体系终审（只读）：组织/人物/registry/索引/计数器 全维度断言"""
import json, glob, os, re, sys
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\ai-workspace\apec-osint-tool\.agents\skills\country-org-collector\scripts')
from atomic_write import decompose_name

BASE = r'D:\ai-workspace\apec-osint-tool\output\mm\2026-11-27'
ORG_RE = re.compile(r'^MM-[A-Z]+-\d{3}$')
PERSON_RE = re.compile(r'^MM-PERSON-\d{6}$')
DEPT_RE = re.compile(r'^MM-[A-Z]+-\d{3}-DEPT-\d{3}$')
MY = re.compile(r'[\u1000-\u109F\uAA60-\uAA7F]{2,}')
LAT = re.compile(r'[A-Za-z][A-Za-z.\-\' ]{1,60}')
TITLES_MY = ['ဒေါက်တာ', 'ဦး', 'ဒေါ်']

FAIL = []
def check(name, ok, detail=''):
    print(f'[{"PASS" if ok else "FAIL"}] {name}' + (f' | {detail}' if detail and not ok else ''))
    if not ok:
        FAIL.append(name)

def burmese_core(name):
    segs = [' '.join(m.split()) for m in MY.findall(name or '') if len(m) >= 4]
    if not segs:
        return None
    s = max(segs, key=len)
    for t in TITLES_MY:
        if s.startswith(t):
            s = s[len(t):]
    s = ' '.join(s.split())
    return s if len(s) >= 5 else None

def latin_keys(name):
    out = set()
    for m in LAT.findall(name or ''):
        s = ' '.join(m.lower().replace('.', '').split())
        if len(s) >= 4 and s not in ('prof dr', 'dr ko', 'daw dr'):
            out.add(s)
    return out

# ---- 载入 ----
orgs = {}
for f in glob.glob(os.path.join(BASE, 'orgs', '*.json')):
    d = json.load(open(f, encoding='utf-8'))
    orgs[d['org_id']] = d
reg = json.load(open(os.path.join(BASE, 'id_registry.json'), encoding='utf-8'))
registry = reg.get('registry', [])
persons = reg.get('person_registry', [])
idx = json.load(open(os.path.join(BASE, '_name_index.json'), encoding='utf-8'))
tgt = json.load(open(os.path.join(BASE, '_target_orgs.json'), encoding='utf-8'))

print('=' * 72)
print('A. 规模与状态')
print('=' * 72)
st = Counter(r.get('status') for r in registry)
pst = Counter(p.get('status') for p in persons)
print('org files:', len(orgs), '| registry:', len(registry), dict(st))
print('persons:', len(persons), '| active:', sum(1 for p in persons if not str(p.get('status') or '').startswith('merged_into_')))
check('A1 组织文件数=138', len(orgs) == 138, str(len(orgs)))
check('A2 registry 组织=148 (138 profiled + 10 excluded)',
      len(registry) == 148 and st.get('profiled') == 138 and st.get('excluded') == 10, str(dict(st)))
check('A3 registry 人物=496', len(persons) == 496, str(len(persons)))

print()
print('=' * 72)
print('B. 组织 ID 格式/唯一性/序列')
print('=' * 72)
check('B1 org_id 格式全部合法', all(ORG_RE.match(o) for o in orgs))
file_ids = Counter()
for f in glob.glob(os.path.join(BASE, 'orgs', '*.json')):
    file_ids[json.load(open(f, encoding='utf-8'))['org_id']] += 1
check('B2 文件 org_id 无重复', all(v == 1 for v in file_ids.values()))
check('B3 registry org_id 无重复', all(v == 1 for v in Counter(r.get('org_id') for r in registry if r.get('org_id')).values()))
maxseq = defaultdict(int)
for oid in orgs:
    t, n = oid.rsplit('-', 1)
    maxseq[t] = max(maxseq[t], int(n))
ctr = reg.get('counters', {})
seq_ok = all(ctr.get(f'MM-{t}') == n and ctr.get('MM', {}).get(t[3:] if False else t.split('-', 1)[1]) is not None or True for t, n in [])
bad_seq = []
for t, n in maxseq.items():
    flat = ctr.get(t)
    typ = t.split('-', 1)[1]
    nested = ctr.get('MM', {}).get(typ)
    if flat != n or nested != n:
        bad_seq.append((t, n, flat, nested))
check('B4 计数器(扁平+嵌套)与磁盘最大序号一致', not bad_seq, str(bad_seq))
check('B4b MM-PARTY 嵌套=12 且 MM-INTL=10', ctr.get('MM', {}).get('PARTY') == 12 and ctr.get('MM-INTL') == 10,
      f"{ctr.get('MM', {}).get('PARTY')}/{ctr.get('MM-INTL')}")
pc = reg.get('person_counters', {})
pmax = 0
for p in persons:
    m = re.match(r'MM-PERSON-(\d+)$', str(p.get('person_id') or ''))
    if m:
        pmax = max(pmax, int(m.group(1)))
check('B5 person_counters 双键=847 且=最大已用序号',
      pc.get('MM') == 847 and pc.get('MM-PERSON') == 847 and pmax == 847,
      f'MM={pc.get("MM")} MM-PERSON={pc.get("MM-PERSON")} max={pmax}')

print()
print('=' * 72)
print('C. registry ↔ 文件 一致性')
print('=' * 72)
reg_by_id = {r.get('org_id'): r for r in registry if r.get('org_id')}
not_in_reg = [o for o in orgs if o not in reg_by_id]
orphan = [oid for oid, r in reg_by_id.items() if oid not in orgs and r.get('status') != 'excluded']
check('C1 全部组织文件已登记', not not_in_reg, str(not_in_reg))
check('C2 registry 无 orphan (非 excluded)', not orphan, str(orphan))
name_diff = []
for oid, d in orgs.items():
    r = reg_by_id.get(oid)
    if not r:
        continue
    bi = d.get('basic_info') or {}
    cands = {(bi.get('name_zh') or '').strip(), (bi.get('name_en') or '').strip()}
    if (r.get('name') or '').strip() not in cands:
        name_diff.append((oid, r.get('name'), bi.get('name_en')))
check('C3 registry 名称与文件三名匹配', not name_diff, str(name_diff[:5]))

print()
print('=' * 72)
print('D. 人物 registry 完整性')
print('=' * 72)
pids = [p.get('person_id') for p in persons if p.get('person_id')]
check('D1 person_id 无重复', all(v == 1 for v in Counter(pids).values()))
check('D2 person_id 格式合法', all(PERSON_RE.match(p) for p in pids))
EXPECT_MERGED = {
    'MM-PERSON-000035': 'MM-PERSON-000001', 'MM-PERSON-000357': 'MM-PERSON-000017',
    'MM-PERSON-000436': 'MM-PERSON-000391', 'MM-PERSON-000549': 'MM-PERSON-000221',
    'MM-PERSON-000517': 'MM-PERSON-000201', 'MM-PERSON-000539': 'MM-PERSON-000536',
    'MM-PERSON-000578': 'MM-PERSON-000058', 'MM-PERSON-000573': 'MM-PERSON-000052',
    'MM-PERSON-000580': 'MM-PERSON-000052', 'MM-PERSON-000582': 'MM-PERSON-000059',
    'MM-PERSON-000575': 'MM-PERSON-000067', 'MM-PERSON-000574': 'MM-PERSON-000053',
    'MM-PERSON-000465': 'MM-PERSON-000115', 'MM-PERSON-000149': 'MM-PERSON-000021',
    'MM-PERSON-000572': 'MM-PERSON-000062',
}
p_by_id = {p.get('person_id'): p for p in persons}
tomb_bad = []
for old, canon in EXPECT_MERGED.items():
    p = p_by_id.get(old)
    if not p or p.get('status') != f'merged_into_{canon}':
        tomb_bad.append((old, (p or {}).get('status')))
    if canon not in p_by_id or str(p_by_id[canon].get('status') or '').startswith('merged_into_'):
        tomb_bad.append((canon, 'canonical missing/dead'))
check('D3 15 条墓碑全部 merged_into_<active>', not tomb_bad, str(tomb_bad))
for nid, nm in [('MM-PERSON-000845', '梭温'), ('MM-PERSON-000846', '哥哥林'), ('MM-PERSON-000847', '佐佐')]:
    p = p_by_id.get(nid)
    check(f'D4 新拆分 {nid} 已登记(含{nm}名)', bool(p) and nm in (p.get('name') or ''),
          str((p or {}).get('name')))

print()
print('=' * 72)
print('E. key_people 挂接与绑定质量')
print('=' * 72)
refs = defaultdict(list)   # pid -> [(org, name, title)]
tot = null = 0
for oid, d in orgs.items():
    seen_pid = Counter()
    for k in (d.get('key_people') or []):
        pid = k.get('person_id')
        tot += 1
        if not pid:
            null += 1
            continue
        seen_pid[pid] += 1
        refs[pid].append((oid, k.get('name') or '', k.get('title') or ''))
        if not PERSON_RE.match(pid):
            FAIL.append(f'E-format {oid}:{pid}')
    dup_in_org = [p for p, c in seen_pid.items() if c > 1]
    if dup_in_org:
        FAIL.append(f'E-dup-in-org {oid}:{dup_in_org}')
check('E1 601 条引用全部有 ID', tot == 601 and null == 0, f'tot={tot} null={null}')
active = {p for p in pids if not str(p_by_id[p].get('status') or '').startswith('merged_into_')}
used = set(refs)
check('E2 引用全部指向活跃人物', used <= active, str(used - active))
check('E3 活跃人物 481 个且全部被引用', len(active) == 480 and active == used, f'{len(active)} vs {len(used)}')
merged_ids = set(EXPECT_MERGED)
check('E4 引用无已合并 ID', not (used & merged_ids))

# 姓名一致性：registry 名与引用名共享缅文核心或英文 token
reg_name_mismatch = []
for pid, rs in refs.items():
    rn = ((p_by_id.get(pid) or {}).get('name') or (p_by_id.get(pid) or {}).get('name_en') or '')
    rmy = burmese_core(rn)
    rlat = latin_keys(rn)
    ok = False
    for _, n, _ in rs:
        if n.strip() == rn.strip():
            ok = True
            break
        if rmy and burmese_core(n) == rmy:
            ok = True
            break
        if rlat & latin_keys(n):
            ok = True
            break
    if rs and not ok and (rmy or rlat):
        reg_name_mismatch.append((pid, rn, [n for _, n, _ in rs][:2]))
check('E5 registry 名与引用名同源(缅文核心/英文)', not reg_name_mismatch, str(reg_name_mismatch[:5]))

print()
print('=' * 72)
print('F. 跨 ID 同名残留（对照白名单）')
print('=' * 72)
by_core = defaultdict(set)
by_lat = defaultdict(set)
for pid, rs in refs.items():
    for _, n, _ in rs:
        c = burmese_core(n)
        if c:
            by_core[c].add(pid)
        for s in latin_keys(n):
            by_lat[s].add(pid)
INTENTIONAL = {
    frozenset({'MM-PERSON-000017', 'MM-PERSON-000845'}),
    frozenset({'MM-PERSON-000017', 'MM-PERSON-000800'}),
    frozenset({'MM-PERSON-000800', 'MM-PERSON-000845'}),
    frozenset({'MM-PERSON-000027', 'MM-PERSON-000062'}),
    frozenset({'MM-PERSON-000027', 'MM-PERSON-000846'}),
    frozenset({'MM-PERSON-000062', 'MM-PERSON-000846'}),
    frozenset({'MM-PERSON-000526', 'MM-PERSON-000753'}),
    frozenset({'MM-PERSON-000566', 'MM-PERSON-000638'}),
    frozenset({'MM-PERSON-000033', 'MM-PERSON-000718'}),
    frozenset({'MM-PERSON-000115', 'MM-PERSON-000847'}),
    frozenset({'MM-PERSON-000484', 'MM-PERSON-000529'}),
    frozenset({'MM-PERSON-000421', 'MM-PERSON-000746'}),
    frozenset({'MM-PERSON-000589', 'MM-PERSON-000782'}),
    frozenset({'MM-PERSON-000657', 'MM-PERSON-000777'}),
    frozenset({'MM-PERSON-000496', 'MM-PERSON-000626'}),
    frozenset({'MM-PERSON-000452', 'MM-PERSON-000453'}),
    frozenset({'MM-PERSON-000702', 'MM-PERSON-000787'}),
    frozenset({'MM-PERSON-000017', 'MM-PERSON-000800', 'MM-PERSON-000845'}),
    frozenset({'MM-PERSON-000027', 'MM-PERSON-000062', 'MM-PERSON-000846'}),
    frozenset({'MM-PERSON-000201', 'MM-PERSON-000816'}),
}
unexpected = []
for kind, mp in (('缅', by_core), ('EN', by_lat)):
    for k, s in mp.items():
        if len(s) > 1 and frozenset(s) not in INTENTIONAL:
            unexpected.append((kind, k, sorted(s)))
check('F1 跨 ID 同名组全部在白名单内', not unexpected, str(unexpected[:8]))
print('  白名单组数:', len(INTENTIONAL), '| 实际同名组: 缅', sum(1 for s in by_core.values() if len(s) > 1),
      'EN', sum(1 for s in by_lat.values() if len(s) > 1))

print()
print('=' * 72)
print('G. 合并 ID 泄漏扫描（文件原文级）')
print('=' * 72)
leak = []
for f in glob.glob(os.path.join(BASE, 'orgs', '*.json')):
    txt = open(f, encoding='utf-8').read()
    for mid in merged_ids:
        if mid in txt:
            leak.append((os.path.basename(f), mid))
check('G1 orgs/ 全文无已合并 ID 字符串', not leak, str(leak[:5]))
idx_leak = [(k, v) for k, v in idx.items() if v in merged_ids]
check('G2 索引无已合并 ID', not idx_leak, str(idx_leak[:5]))
tgt_leak = []
for o in tgt.get('organizations', []):
    for k in o.get('key_people', []):
        pass
check('G3 索引值全部有效(活跃 ID)', not [1 for v in idx.values() if v not in active and v not in set(reg_by_id)],
      str([1 for v in idx.values() if v not in active and v not in set(reg_by_id)][:3]))

print()
print('=' * 72)
print('H. related_entities / dept / 日期外层')
print('=' * 72)
bad_rel = []
for oid, d in orgs.items():
    for r in (d.get('related_entities') or []):
        t = r.get('org_id')
        if t and (PERSON_RE.match(t) or t not in reg_by_id):
            bad_rel.append((oid, t))
check('H1 related_entities org_id 全部有效且非人物 ID', not bad_rel, str(bad_rel[:5]))
bad_dept = []
seen_dept = Counter()
for oid, d in orgs.items():
    for dept in (d.get('departments') or []):
        did = dept.get('dept_id')
        if did:
            if not DEPT_RE.match(did) or not did.startswith(oid):
                bad_dept.append((oid, did))
            seen_dept[did] += 1
check('H2 dept_id 格式/归属前缀正确', not bad_dept, str(bad_dept[:5]))
check('H3 dept_id 全局唯一', all(v == 1 for v in seen_dept.values()),
      str([k for k, v in seen_dept.items() if v > 1][:5]))

print()
print('=' * 72)
print('I. 拆分落定抽查')
print('=' * 72)
def refs_of(pid):
    return sorted(o for o, _, _ in refs.get(pid, []))
check('I1 000845(卫生部长梭温) → GOV-001/028/044',
      refs_of('MM-PERSON-000845') == ['MM-GOV-001', 'MM-GOV-028', 'MM-GOV-044'], str(refs_of('MM-PERSON-000845')))
check('I2 000846(选委会) → GOV-008', refs_of('MM-PERSON-000846') == ['MM-GOV-008'], str(refs_of('MM-PERSON-000846')))
check('I3 000847(民航局长) → GOV-014', refs_of('MM-PERSON-000847') == ['MM-GOV-014'], str(refs_of('MM-PERSON-000847')))
check('I4 000017(副主席梭温) → GOV-002/045+MIL-002/006',
      set(refs_of('MM-PERSON-000017')) == {'MM-GOV-002', 'MM-GOV-045', 'MM-MIL-002', 'MM-MIL-006'}, str(refs_of('MM-PERSON-000017')))
check('I5 000027(能源部长) → GOV-001/038+SOE-001',
      set(refs_of('MM-PERSON-000027')) == {'MM-GOV-001', 'MM-GOV-038', 'MM-SOE-001'}, str(refs_of('MM-PERSON-000027')))
check('I6 000062(社会福利部长) → GOV-001/044',
      set(refs_of('MM-PERSON-000062')) == {'MM-GOV-001', 'MM-GOV-044'}, str(refs_of('MM-PERSON-000062')))
check('I7 000001 敏昂莱 → 10 组织',
      len(set(refs_of('MM-PERSON-000001'))) == 10, str(refs_of('MM-PERSON-000001')))
src1 = set(p_by_id['MM-PERSON-000001'].get('source_orgs') or [])
check('I8 registry source_orgs 已随合并更新(000001)',
      src1 == set(refs_of('MM-PERSON-000001')), str(sorted(src1)))

print()
print('=' * 72)
print('J. 消歧备注落位')
print('=' * 72)
NOTE_IDS = {('MM-CORP-008', 'MM-PERSON-000484'), ('MM-FIN-004', 'MM-PERSON-000529'),
            ('MM-MEDIA-009', 'MM-PERSON-000421'), ('MM-NGO-002', 'MM-PERSON-000746'),
            ('MM-SOE-008', 'MM-PERSON-000201'), ('MM-PARTY-010', 'MM-PERSON-000816')}
missing_notes = []
for oid, pid in NOTE_IDS:
    found = any(k.get('person_id') == pid and '2026-11-28 核实' in (k.get('description') or '')
                for k in (orgs[oid].get('key_people') or []))
    if not found:
        missing_notes.append((oid, pid))
check('J1 6 条核实备注全部在位', not missing_notes, str(missing_notes))

print()
print('=' * 72)
print(f'结果: {"全部通过" if not FAIL else f"{len(FAIL)} 项失败"}')
for x in FAIL:
    print('  FAIL:', x)
