#!/usr/bin/env python3
"""
validate_schema.py — Validate org/person JSON files against schema rules
Usage:
  python validate_schema.py output/kr/2026-04-28 [--fix] [--score] [--strict]
  python validate_schema.py output/kr/2026-04-28 --file orgs/KR-GOV-001.json [--fix] [--score]
  --fix     Auto-fix Unicode smart quotes
  --score   Auto-calculate and update completeness_score
  --strict  Data-quality gate: escalate ironrule checks (event sources, related_entities
            org_id/relationship_type, key_people person_id, extra fields, empty-string IDs,
            self-references) to errors; cross-ref dangling refs and person registry
            listed/profiled-without-file also become errors. CJK naming rules only apply
            to CJK-region datasets (CN/HK/TW/MO) to avoid false positives on Latin datasets.
"""

import sys; sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')

import json
import os
import re
import glob
import argparse
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)

try:
    from atomic_write import decompose_name, normalize_name
except Exception:  # pragma: no cover - standalone fallback
    decompose_name = None
    def normalize_name(x):
        return (x or "").strip().lower()

# --- ID Patterns ---
ORG_ID_RE = re.compile(r'^[A-Z]{2}-[A-Z]+-[0-9]{3}$')
PERSON_ID_RE = re.compile(r'^[A-Z]{2}-PERSON-[0-9]{6}$')
DEPT_ID_RE = re.compile(r'^[A-Z]{2}-[A-Z]+-[0-9]{3}-DEPT-[0-9]{3}$')
QID_RE = re.compile(r'^Q[0-9]+$')
ISO3_RE = re.compile(r'^[A-Z]{3}$')
ISO2_RE = re.compile(r'^[A-Z]{2}$')
PLACEHOLDER_ID_RE = re.compile(r'(UNKNOWN|^unknown$|REL-|EXT-|000000|^N/?A$)', re.I)
STRICT_DATE_RE = re.compile(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')

# Official ISO 3166-1 alpha-3 codes. *_iso3 fields must be in this set —
# format-only checks ([A-Z]{3}) let fabricated codes like "LYP" (= ISO2+"P") through.
VALID_ISO3 = frozenset("""
AFG ALB DZA AND AGO ATG ARG ARM AUS AUT AZE
BHS BHR BGD BRB BLR BEL BLZ BEN BTN BOL BIH BWA BRN BGR BFA BDI
CPV CMR CAN CAF TCD CHL CHN COL COM COG COD CRI CIV HRV CUB CYP CZE
DNK DJI DMA DOM ECU EGY SLV GNQ ERI EST SWZ ETH
FJI FIN FRA GAB GMB GEO DEU GHA GRC GRD GTM GIN GNB GUY HTI HND HUN
ISL IND IDN IRN IRQ IRL ISR ITA
JAM JPN JOR KAZ KEN KIR PRK KOR KWT KGZ
LAO LVA LBN LSO LBR LBY LIE LTU LUX
MDG MWI MYS MDV MLI MLT MHL MRT MUS MEX FSM MDA MCO MNG MNE MAR MOZ MMR
NAM NRU NPL NLD NZL NIC NER NGA MKD NOR
OMN PAK PLW PAN PNG PRY PER PHL POL PRT
QAT ROU RUS RWA KNA LCA VCT WSM SMR STP SAU SEN SRB SYC SLE SGP SVK SVN
SLB SOM ZAF SSD ESP LKA SDN SUR SWE CHE SYR
TWN TJK TZA THA TLS TGO TON TTO TUN TUR TKM TUV
UGA UKR ARE GBR USA URY UZB VUT VAT VEN VNM YEM ZMB ZWE
AIA ATA ABW ALA BMU BVT BES IOT CYM COK CXR CCK CUW FLK FRO
GUF PYF GLP GUM GGY HMD HKG IMN JEY MAC MAF MSR NCL NIU NFK MNP
PCN PSE PRI REU BLM SHN SPM SXM SGS SJM VGB WLF ESH ATF
""".split())
FLEXIBLE_DATE_RE = re.compile(r'^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$')
SMART_QUOTES_RE = re.compile(r'[“”„‟]')

# --- Strict mode globals (set in main()) ---
STRICT = False          # --strict: ironrule checks escalate to errors
DATASET_ISO = None      # e.g. 'HK' — derived from output dir path; drives CJK-region rules
CJK_RULE_REGIONS = {'CN', 'HK', 'TW', 'MO'}  # regions where Chinese-naming rules apply


# --- Load enums from JSON Schema files ---
def load_schema_enums():
    enums = {}
    for schema_file in ("org_profile_schema.json", "person_profile_schema.json"):
        path = os.path.join(SKILL_DIR, schema_file)
        if not os.path.exists(path):
            print(f"WARNING: Schema file not found: {path}", file=sys.stderr)
            continue
        with open(path, encoding='utf-8') as f:
            schema = json.load(f)
        for name, defn in schema.get("$defs", {}).items():
            if "enum" in defn:
                enums[name] = set(defn["enum"])
    return enums

ENUMS = load_schema_enums()

# Load full schemas: derive allowed top-level keys from "properties" (no hardcoding)
def load_schemas():
    schemas = {}
    for key, fname in (("org", "org_profile_schema.json"), ("person", "person_profile_schema.json")):
        path = os.path.join(SKILL_DIR, fname)
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                schemas[key] = json.load(f)
    return schemas

SCHEMAS = load_schemas()
ORG_TOP_FIELDS = set(SCHEMAS.get("org", {}).get("properties", {}).keys())
PERSON_TOP_FIELDS = set(SCHEMAS.get("person", {}).get("properties", {}).keys())
# Legacy compatibility keys tolerated on person files (present in older data, not in schema)
PERSON_TOP_STRICT_ALLOW = PERSON_TOP_FIELDS | {'org_ids', 'name_ko', 'name_local'}

# Nested-array field whitelists (from rules handbook; strict mode flags anything else)
# note: key_people.name_en is an accepted supplementary convention in org key_people entries
KP_FIELDS = {'person_id', 'name', 'name_en', 'title', 'title_description', 'description', 'source'}
RELATED_FIELDS = {'org_id', 'org_name', 'org_type', 'org_description', 'relationship_type'}
REL_FIELDS = {'person_id', 'person_name', 'relationship_type', 'description', 'source', 'name', 'corroborating_sources', 'relationship', 'notes', 'org_id', 'description_note', 'related_person_id'}
WORK_FIELDS = {'organization', 'org_id', 'position', 'start_date', 'end_date', 'description', 'source', 'is_current', 'note', 'notes', 'corroborating_sources', 'position_en', 'end_date_note', 'start_date_note', 'location', 'org_name_note', 'org_id_note', 'rank_note', 'title_en', 'position_th', 'organization_th', 'start_year', 'end_year'}
EDU_FIELDS = {'institution', 'degree', 'field', 'start_date', 'end_date', 'description', 'source', 'country', 'level', 'note', 'notes', 'degree_zh', 'end_year', 'start_year', 'location', 'source_note', 'institution_zh', 'institution_en', 'period', 'honors', 'credential'}

# Map schema def names to convenient aliases
ORG_TYPES = ENUMS.get("org_type_enum", set())
ORG_SUBTYPES = ENUMS.get("org_subtype_enum", set())
RELATIONSHIP_TYPES = ENUMS.get("relationship_type_enum", set())
SOCIAL_PLATFORMS = ENUMS.get("social_platform_enum", set())

SOCIAL_ACCT_ALLOWED_KEYS = {"platform", "account_name", "url", "source",
                            "source_note", "nickname", "username", "user_id"}


def _check_social_entry(r, i, sa, kind):
    """Shared social_accounts entry checks (source code map + extra keys)."""
    if not isinstance(sa, dict):
        return
    src = sa.get("source")
    if src is not None:
        if not isinstance(src, int) or isinstance(src, bool):
            r.error(f"social_accounts[{i}].source must be an integer code or null, "
                    f"got {type(src).__name__}")
        elif src not in PLATFORM_SOURCE_CODES.values():
            r.error(f"social_accounts[{i}].source {src} not in platform code map")
    extra = set(sa.keys()) - SOCIAL_ACCT_ALLOWED_KEYS
    if extra:
        r.error(f"social_accounts[{i}] extra fields {sorted(extra)} "
                f"(allowed: platform/account_name/url/source/source_note/"
                f"nickname/username/user_id)")
INDUSTRIES = ENUMS.get("industry_enum", set())
GENDERS = ENUMS.get("gender_enum", set())
CONTACT_TYPES = ENUMS.get("contact_type_enum", set())
DEGREE_LEVELS = ENUMS.get("degree_level_enum", set())
PERSON_REL_TYPES = ENUMS.get("person_relationship_type_enum", set())
FAMILY_RELATIONS = ENUMS.get("family_relation_enum", set())


# --- Helpers ---
def _has_cjk(s):
    return bool(re.search(r'[\u4e00-\u9fff]', s or ''))


def _bracket_reversed(name):
    """True if '本地语言 (中文)' — Chinese appears inside brackets but not before them.
    CJK-region rule: Chinese must come first: '中文 (English)'."""
    m = re.match(r'^([^（(]*)[(（]([^)）]*)[)）]\s*$', name or '')
    if not m:
        return False
    before, inside = m.group(1), m.group(2)
    return _has_cjk(inside) and not _has_cjk(before)


def _cjk_region_rules_apply():
    return DATASET_ISO in CJK_RULE_REGIONS


# --- Language-convention policy (2026-11-12, all datasets) ---
# Datasets where the person `name` field may legitimately be pure Chinese
# (ethnic-Chinese officials; per person_collection_rules.md policy 4).
ETHNIC_CN_OK_CC = {"my", "sg", "bn"}
# Latin middle-initial pattern in name_zh is tolerated (e.g. 贾斯汀·G·库珀).
LATIN_INITIAL = re.compile(r"(?:^|[·\s])[A-Za-z](?=\.|$)")


def _name_zh_pure_violation(zh):
    """True if name_zh contains Latin that is NOT a tolerated middle initial."""
    if not zh:
        return False
    stripped = LATIN_INITIAL.sub("", zh)
    return bool(re.search(r"[A-Za-z]", stripped))


class ValidationResult:
    def __init__(self, filepath):
        self.filepath = filepath
        self.errors = []
        self.warnings = []
        self.fixes = []

    @property
    def ok(self):
        return len(self.errors) == 0

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def fix(self, msg):
        self.fixes.append(msg)


def validate_date(value, strict=True, field_name="date"):
    if value is None:
        return None
    if not isinstance(value, str):
        return f"{field_name}: expected string, got {type(value).__name__}"
    pattern = STRICT_DATE_RE if strict else FLEXIBLE_DATE_RE
    if not pattern.match(value):
        expected = "YYYY-MM-DD" if strict else "YYYY / YYYY-MM / YYYY-MM-DD"
        return f"{field_name}: '{value}' does not match {expected}"
    return None


def check_smart_quotes(obj, path=""):
    findings = []
    if isinstance(obj, str):
        matches = SMART_QUOTES_RE.findall(obj)
        if matches:
            findings.append((path, matches))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            findings.extend(check_smart_quotes(v, f"{path}.{k}" if path else k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            findings.extend(check_smart_quotes(v, f"{path}[{i}]"))
    return findings


def fix_smart_quotes(data):
    changed = False
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, str):
                fixed = SMART_QUOTES_RE.sub('"', v)
                if fixed != v:
                    data[k] = fixed
                    changed = True
            elif isinstance(v, (dict, list)):
                if fix_smart_quotes(v):
                    changed = True
    elif isinstance(data, list):
        for i, v in enumerate(data):
            if isinstance(v, str):
                fixed = SMART_QUOTES_RE.sub('"', v)
                if fixed != v:
                    data[i] = fixed
                    changed = True
            elif isinstance(v, (dict, list)):
                if fix_smart_quotes(v):
                    changed = True
    return changed


# --- Normalize enum values ---
DEGREE_NORMALIZE = {
    'phd': 'doctorate', 'elementary': 'primary', 'primary_school': 'primary',
    'middle_school': 'high_school', 'highschool': 'high_school',
    'bachelors': 'bachelor', 'masters': 'master', 'doctoral': 'doctorate',
    'undergraduate': None, 'dropped_out': None, 'jd': 'professional',
    'mba': 'master', 'llb': 'bachelor', 'llm': 'master', 'md': 'professional',
    'ma': 'master', 'ms': 'master', 'bs': 'bachelor', 'ba': 'bachelor',
}

PLATFORM_NORMALIZE = {
    'Facebook': 'facebook', 'Instagram': 'instagram', 'YouTube': 'youtube',
    'Twitter': 'twitter', 'X (Twitter)': 'twitter', 'X/Twitter': 'twitter',
    'Twitter/X': 'twitter', 'X': 'twitter', 'x': 'twitter',
    'twitter_x': 'twitter', 'LinkedIn': 'linkedin',
    'TikTok': 'tiktok', 'Telegram': 'telegram', 'Threads': 'threads',
    'Naver Blog': 'other', 'Naver blog': 'other', 'Blog': 'other',
    'KakaoTalk': 'other', 'Kakao': 'other',
    'bluesky': 'other', 'Google Scholar': 'other', 'researchgate': 'other',
    'orcid': 'other', 'Linktree': 'other', 'blogspot': 'other',
    'WordPress': 'other', 'blog': 'other',
}

# numeric source codes per platform (user-defined mapping, 2026-11-12)
PLATFORM_SOURCE_CODES = {
    'twitter': 3, 'facebook': 6, 'instagram': 8, 'youtube': 9,
    'odnoklassniki': 10, 'vkontakte': 11, 'weibo': 14, 'reddit': 15,
    'tumblr': 16, 'linkedin': 17, 'telegram': 19, 'whatsapp': 20,
    'line': 21, 'wechat': 23, 'threads': 24, 'snapchat': 25, 'tiktok': 29,
}

SOCIAL_PLATFORM_ENUM = {
    'twitter', 'facebook', 'instagram', 'youtube', 'linkedin', 'telegram',
    'tiktok', 'threads', 'wechat', 'weibo', 'github', 'gitlab', 'medium',
    'substack', 'mastodon', 'whatsapp', 'line', 'snapchat', 'tumblr',
    'odnoklassniki', 'vkontakte', 'reddit', 'other',
}

CONTACT_TYPE_NORMALIZE = {
    'facebook': 'other', 'instagram': 'other', 'youtube': 'other',
    'twitter': 'other', 'blog': 'other', 'office_phone': 'phone',
    'office_room': 'other', 'office': 'other', 'address': 'other',
    'fax_number': 'fax', 'kakao': 'other', 'homepage': 'website',
    'naver_blog': 'other',
}

FAMILY_NORMALIZE = {
    '配偶': 'spouse', '妻子': 'spouse', '丈夫': 'spouse',
    '父亲': 'father', '母亲': 'mother', '儿子': 'son', '女儿': 'daughter',
    '子女': 'other', '兄弟': 'brother', '姐妹': 'sister',
}

REL_TYPE_NORMALIZE = {
    '政治上级/特别辅佐': 'superior', '政治同僚': 'colleague',
    '政治盟友': 'political_ally', '政治对手': 'political_rival',
    '选举对手': 'political_rival', '盟友': 'political_ally',
    '对手': 'rival', '上司': 'superior', '下属': 'subordinate',
    '同僚': 'colleague',
}

ALLOWED_PERSON_TOP = {
    'person_id', 'wikidata_qid', 'name_zh', 'name', 'name_en', 'name_local',
    'aliases', 'nationality', 'gender', 'birth_date', 'birth_place', 'contacts',
    'current_positions', 'education', 'work_experience', 'person_relationships',
    'social_accounts', 'family_members', 'political_stances', 'major_achievements',
    'biography_summary', 'profile', 'collection_meta', 'org_ids', 'name_ko',
}

_KO_FIRST_PAT = re.compile(r'([가-힣][가-힣\s·\w./-]*)\s*[（(]([^)）]+)[)）]')


def _degree_pattern_fallback(deg):
    """Map Chinese/compound degree strings to enum via substring patterns (order matters)."""
    low = deg.lower()
    if re.search(r'副学士|副學士|associate|diploma|文憑|文凭', low):
        return 'associate'
    if re.search(r'博士|ph\.?d|doctor|dba', low):
        return 'doctorate'
    if re.search(r'硕士|碩士|mba|master', low):
        return 'master'
    if re.search(r'学士|學士|bachelor|llb', low):
        return 'bachelor'
    if re.search(r'jd|會計師|会计师|特許|特许|律師|律师|cfa|cpa|acca|fcca|hkicpa|专业资|專業資', low):
        return 'professional'
    if re.search(r'中学|中學|high.?school|secondary', low):
        return 'high_school'
    if re.search(r'小学|小學|primary', low):
        return 'primary'
    return None  # unmapped -> null (previous behavior)


def normalize_data(data, is_person=True):
    """Auto-fix common issues: enums, dates, extra fields, Korean-first text."""
    fixes = []

    if not isinstance(data, dict):
        return fixes

    # Remove extra top-level fields
    if is_person:
        extra = set(data.keys()) - ALLOWED_PERSON_TOP
        for key in extra:
            del data[key]
            fixes.append(f"removed extra field '{key}'")
    elif ORG_TOP_FIELDS:
        extra = set(data.keys()) - ORG_TOP_FIELDS
        for key in extra:
            del data[key]
            fixes.append(f"removed extra field '{key}'")

    # Normalize degree enums
    for i, edu in enumerate(data.get('education', [])):
        deg = edu.get('degree')
        if deg and isinstance(deg, str):
            if deg not in DEGREE_LEVELS:
                new = DEGREE_NORMALIZE.get(deg.lower())
                if new is None:
                    new = _degree_pattern_fallback(deg)
                if new != deg:
                    edu['degree'] = new
                    fixes.append(f"education[{i}].degree: '{deg}' -> '{new}'")

    # Normalize platform enums
    for i, sa in enumerate(data.get('social_accounts', [])):
        plat = sa.get('platform', '')
        if plat and plat not in SOCIAL_PLATFORMS:
            new = PLATFORM_NORMALIZE.get(plat)
            if not new and plat.lower() in SOCIAL_PLATFORMS:
                new = plat.lower()
            if not new:
                new = 'other'
            sa['platform'] = new
            fixes.append(f"social_accounts[{i}].platform: '{plat}' -> '{new}'")

    # Normalize contact types
    for i, c in enumerate(data.get('contacts', [])):
        ct = c.get('type', '')
        if ct and ct not in CONTACT_TYPES:
            new = CONTACT_TYPE_NORMALIZE.get(ct, 'other')
            c['type'] = new
            fixes.append(f"contacts[{i}].type: '{ct}' -> '{new}'")

    # Normalize family relationship enums
    for i, fm in enumerate(data.get('family_members', [])):
        rel = fm.get('relationship', '')
        if rel and rel not in FAMILY_RELATIONS:
            new = FAMILY_NORMALIZE.get(rel, 'other')
            fm['relationship'] = new
            fixes.append(f"family_members[{i}].relationship: '{rel}' -> '{new}'")

    # Normalize person_relationships relationship_type
    for i, rel in enumerate(data.get('person_relationships', [])):
        rt = rel.get('relationship_type', '')
        if rt and rt not in PERSON_REL_TYPES:
            new = REL_TYPE_NORMALIZE.get(rt, 'other')
            rel['relationship_type'] = new
            fixes.append(f"person_relationships[{i}].relationship_type: '{rt}' -> '{new}'")

    # Fix date ranges (e.g., "2019-2020" -> "2019")
    date_range_pat = re.compile(r'^(\d{4})-\d{4}$')
    date_slash_pat = re.compile(r'^(\d{4})/')
    date_range_to_pat = re.compile(r'^(\d{4}-\d{2}-\d{2})至')
    for field_list in ['major_achievements', 'political_stances']:
        for i, item in enumerate(data.get(field_list, [])):
            dt = item.get('date', '')
            if not dt or not isinstance(dt, str):
                continue
            m = date_range_pat.match(dt)
            if m:
                item['date'] = m.group(1)
                fixes.append(f"{field_list}[{i}].date: '{dt}' -> '{m.group(1)}'")
                continue
            m = date_range_to_pat.match(dt)
            if m:
                item['date'] = m.group(1)
                fixes.append(f"{field_list}[{i}].date: '{dt}' -> '{m.group(1)}'")
                continue
            m = date_slash_pat.match(dt)
            if m:
                item['date'] = m.group(1)
                fixes.append(f"{field_list}[{i}].date: '{dt}' -> '{m.group(1)}'")
                continue
            if dt == '长期':
                item['date'] = '2024'
                fixes.append(f"{field_list}[{i}].date: '长期' -> '2024'")

    # Fix Korean-first text: "한글（中文）" -> "中文（한글）"
    for field_list in ['work_experience', 'education']:
        for i, item in enumerate(data.get(field_list, [])):
            for key in ('organization', 'position', 'institution', 'field'):
                val = item.get(key, '')
                if not val or not isinstance(val, str):
                    continue
                def _swap_korean(m):
                    outer = m.group(1).strip()
                    inner = m.group(2).strip()
                    has_ko = bool(re.search(r'[가-힣]', outer))
                    has_zh = bool(re.search(r'[一-鿿]', inner))
                    if has_ko and has_zh:
                        return f'{inner}（{outer}）'
                    return m.group(0)
                new_val = _KO_FIRST_PAT.sub(_swap_korean, val)
                if new_val != val:
                    item[key] = new_val
                    fixes.append(f"{field_list}[{i}].{key}: swapped Korean-first -> Chinese-first")

    return fixes


def load_json_file(fpath):
    with open(fpath, encoding='utf-8') as f:
        return json.load(f)


def save_json_file(fpath, data):
    # Atomic write (tempfile + fsync + os.replace) via shared helper
    sys.path.insert(0, SCRIPT_DIR)
    from atomic_write import atomic_json_write
    atomic_json_write(fpath, data)


# --- Completeness Scoring ---
def calc_org_score(data):
    filled = 0
    total = 0

    bi = data.get("basic_info", {})
    for f in ["name_original", "name_en", "name_zh", "website",
              "founded_date", "country_iso3", "hq_country_iso3", "org_type", "org_subtype"]:
        total += 1
        if bi.get(f):
            filled += 1

    for field, weight, cap in [
        ("key_people", 3, 5),
        ("social_accounts", 2, 4),
        ("recent_events", 3, 5),
        ("related_entities", 2, 4),
        ("departments", 1, 3),
        ("digital_assets", 1, 3),
    ]:
        items = data.get(field, [])
        total += weight * cap
        filled += weight * min(len([x for x in items if x]), cap)

    for field, weight in [("core_business", 8), ("apec_stance", 4)]:
        total += weight
        val = data.get(field)
        if val and isinstance(val, str):
            filled += weight if len(val) >= 100 else weight // 2

    total += 2
    profile = data.get("profile")
    if isinstance(profile, dict) and profile.get("source_url"):
        filled += 2

    return min(round(filled / total * 100), 100) if total > 0 else 0


def calc_person_score(data):
    filled = 0
    total = 0

    for f in ["name", "name_en", "name_zh", "nationality", "gender", "birth_date", "birth_place"]:
        total += 1
        if data.get(f):
            filled += 1

    # biography_summary
    total += 12
    bio = data.get("biography_summary")
    if bio and isinstance(bio, str):
        if len(bio) >= 200:
            filled += 12
        elif len(bio) >= 100:
            filled += 8
        else:
            filled += 4

    for field, weight, cap in [
        ("education", 2, 4),
        ("work_experience", 3, 5),
        ("social_accounts", 2, 4),
        ("political_stances", 2, 4),
        ("person_relationships", 2, 4),
        ("major_achievements", 2, 4),
        ("family_members", 1, 3),
        ("contacts", 1, 2),
    ]:
        items = data.get(field, [])
        total += weight * cap
        filled += weight * min(len([x for x in items if x]), cap)

    total += 2
    if data.get("wikidata_qid"):
        filled += 1
    profile = data.get("profile")
    if isinstance(profile, dict) and profile.get("source_url"):
        filled += 1

    return min(round(filled / total * 100), 100) if total > 0 else 0


# --- Validation ---
def validate_org_profile(data, filepath):
    r = ValidationResult(filepath)

    # profile must be a dict (avatar ref) or null — never a bare string
    pv = data.get("profile")
    if pv is not None and not isinstance(pv, dict):
        r.error(f"profile must be an object or null, got {type(pv).__name__} "
                f"(avatar ref: source_url/local_path; org description belongs in core_business)")

    org_id = data.get("org_id", "")
    if not org_id:
        r.error("missing org_id")
    elif not ORG_ID_RE.match(org_id):
        r.error(f"org_id '{org_id}' does not match pattern {{ISO2}}-{{TYPE}}-{{SEQ}}")

    bi = data.get("basic_info")
    if not bi:
        r.error("missing basic_info")
        return r

    required_bi = ["name_original", "name_en", "org_type", "org_subtype", "country_iso3", "hq_country_iso3"]
    for f in required_bi:
        if not bi.get(f):
            r.warn(f"basic_info.{f} is empty")

    if bi.get("org_type") and bi["org_type"] not in ORG_TYPES:
        r.error(f"basic_info.org_type '{bi['org_type']}' not in valid org_types")
    if bi.get("org_subtype") and bi["org_subtype"] not in ORG_SUBTYPES:
        r.error(f"basic_info.org_subtype '{bi['org_subtype']}' not in valid org_subtypes")
    if bi.get("country_iso3") and bi["country_iso3"] not in VALID_ISO3:
        r.error(f"basic_info.country_iso3 '{bi['country_iso3']}' is not a valid ISO 3166-1 alpha-3 code")
    if bi.get("hq_country_iso3") and bi["hq_country_iso3"] not in VALID_ISO3:
        r.error(f"basic_info.hq_country_iso3 '{bi['hq_country_iso3']}' is not a valid ISO 3166-1 alpha-3 code")

    err = validate_date(bi.get("founded_date"), strict=True, field_name="basic_info.founded_date")
    if err:
        r.error(err)

    for i, sa in enumerate(data.get("social_accounts", [])):
        if not sa.get("platform"):
            r.warn(f"social_accounts[{i}].platform is empty")
        elif sa["platform"] not in SOCIAL_PLATFORMS:
            r.error(f"social_accounts[{i}].platform '{sa['platform']}' not valid")
        if not sa.get("url"):
            r.warn(f"social_accounts[{i}].url is empty")
        _check_social_entry(r, i, sa, "org")

    for i, kp in enumerate(data.get("key_people", [])):
        if not kp.get("name"):
            (r.error if STRICT else r.warn)(f"key_people[{i}].name is empty")
        if not kp.get("title"):
            r.warn(f"key_people[{i}].title is empty")
        pid = kp.get("person_id")
        if pid and not PERSON_ID_RE.match(pid):
            r.error(f"key_people[{i}].person_id '{pid}' invalid format")

    # --- Strict-mode org checks (ironrule escalations) ---
    if STRICT:
        top_extra = set(data.keys()) - ORG_TOP_FIELDS
        for k in sorted(top_extra):
            r.error(f"strict: extra top-level field '{k}' not in org schema")
        if not (bi.get("name_zh") or "").strip():
            r.error("strict: basic_info.name_zh is empty")

        kp_allowed = KP_FIELDS
        for i, kp in enumerate(data.get("key_people", [])):
            extra = set(kp.keys()) - kp_allowed
            if extra:
                r.error(f"strict: key_people[{i}] extra fields {sorted(extra)}")
            if not (kp.get("person_id") or "").strip():
                if (kp.get("name") or "").strip():
                    r.warn(f"strict: key_people[{i}].person_id is null (name-only entry, no profile linked - acceptable per Plan A)")
                else:
                    r.error(f"strict: key_people[{i}].person_id is null/missing and no name (empty entry)")
            nm = kp.get("name") or ""
            if _cjk_region_rules_apply():
                if nm and not _has_cjk(nm):
                    r.error(f"strict: key_people[{i}].name '{nm}' has no Chinese (CJK region)")
                elif nm and _bracket_reversed(nm):
                    r.error(f"strict: key_people[{i}].name '{nm}' bracket direction reversed (expected 中文 (English))")

        rel_allowed = RELATED_FIELDS
        for i, re_ in enumerate(data.get("related_entities", [])):
            # org_id missing → strict WARNING only: datasets may deliberately keep
            # unregistered orgs as description-only references (approved downgrade)
            if not (re_.get("org_id") or "").strip():
                r.warn(f"strict: related_entities[{i}].org_id is null/missing (description-only reference)")
            if not (re_.get("relationship_type") or "").strip():
                r.error(f"strict: related_entities[{i}].relationship_type is null/missing")
            extra = set(re_.keys()) - rel_allowed
            if extra:
                r.error(f"strict: related_entities[{i}] extra fields {sorted(extra)}")

        for i, ev in enumerate(data.get("recent_events", [])):
            if not (ev.get("source") or "").strip():
                r.error(f"strict: recent_events[{i}].source is missing (every event needs a traceable source URL)")

    for i, dept in enumerate(data.get("departments", [])):
        if not dept.get("dept_id"):
            r.warn(f"departments[{i}].dept_id is empty")
        elif not DEPT_ID_RE.match(dept["dept_id"]):
            r.error(f"departments[{i}].dept_id '{dept['dept_id']}' invalid format")
        if not dept.get("name"):
            r.warn(f"departments[{i}].name is empty")

    for i, ev in enumerate(data.get("recent_events", [])):
        err = validate_date(ev.get("date"), strict=True, field_name=f"recent_events[{i}].date")
        if err:
            r.error(err)
        if not ev.get("title"):
            r.warn(f"recent_events[{i}].title is empty")
        if not ev.get("description"):
            r.warn(f"recent_events[{i}].description is empty")

    for i, re_ in enumerate(data.get("related_entities", [])):
        if not re_.get("org_name"):
            r.warn(f"related_entities[{i}].org_name is empty")
        if re_.get("relationship_type") and re_["relationship_type"] not in RELATIONSHIP_TYPES:
            r.error(f"related_entities[{i}].relationship_type '{re_['relationship_type']}' not in standard enum")

    for i, ind in enumerate(data.get("industries", [])):
        if ind not in INDUSTRIES:
            r.error(f"industries[{i}] '{ind}' not in valid industries")

    for field in ("apec_stance", "core_business"):
        val = data.get(field)
        if val is not None and not isinstance(val, str):
            r.error(f"{field}: expected string or null, got {type(val).__name__}")

    meta = data.get("collection_meta", {})
    err = validate_date(meta.get("collection_date"), strict=True, field_name="collection_meta.collection_date")
    if err:
        r.error(err)
    score = meta.get("completeness_score")
    if score is not None and (not isinstance(score, int) or score < 0 or score > 100):
        r.error(f"completeness_score {score} out of range [0, 100]")

    return r


def validate_person_profile(data, filepath):
    r = ValidationResult(filepath)

    # profile must be a dict (avatar ref) or null — never a bare string
    pv = data.get("profile")
    if pv is not None and not isinstance(pv, dict):
        r.error(f"profile must be an object or null, got {type(pv).__name__} "
                f"(avatar ref: source_url/local_path)")

    pid = data.get("person_id", "")
    if not pid:
        r.error("missing person_id")
    elif not PERSON_ID_RE.match(pid):
        r.error(f"person_id '{pid}' does not match pattern {{ISO2}}-PERSON-{{SEQ(6)}}")

    for f in ["name", "name_en", "nationality", "gender"]:
        if not data.get(f):
            r.error(f"missing required field: {f}")

    # --- Language-convention checks (all datasets; warnings) ---
    _lang_cc = (os.path.normpath(filepath).replace(os.sep, "/").split("/"))[-4]
    _lname = data.get("name") or ""
    _lzh = data.get("name_zh") or ""
    _len_ = data.get("name_en") or ""
    if _lang_cc not in CJK_RULE_REGIONS and _lang_cc != "jp" and _lname \
            and _has_cjk(_lname) and _lang_cc not in ETHNIC_CN_OK_CC:
        r.warn(f"language: name '{_lname}' contains Chinese (native name should be in "
               f"official language; ethnic-Chinese MY/SG/BN names are legal)")
    if not _lzh:
        r.warn("language: name_zh is empty")
    elif _name_zh_pure_violation(_lzh):
        r.warn(f"language: name_zh '{_lzh}' contains non-initial Latin/other-script")
    if _len_ and _has_cjk(_len_):
        r.warn(f"language: name_en '{_len_}' contains Chinese")
    if _lang_cc == "kr" and _lname and not re.search(r"[\uac00-\ud7af]", _lname):
        r.warn(f"language: KR name '{_lname}' lacks Hangul")
    for _arr, _key in [("person_relationships", "person_name"),
                       ("family_members", "name"),
                       ("work_experience", "organization"),
                       ("education", "institution")]:
        for _i, _it in enumerate(data.get(_arr) or []):
            if not isinstance(_it, dict):
                continue
            _v = _it.get(_key) or ""
            if not _v:
                continue
            if _bracket_reversed(_v):
                r.warn(f"language: {_arr}[{_i}].{_key} bracket order reversed "
                       f"(expected 中文(原文))")
            elif _lang_cc not in CJK_RULE_REGIONS and not _has_cjk(_v):
                r.warn(f"language: {_arr}[{_i}].{_key} lacks Chinese "
                       f"(brand exemption OK if no established name)")

    nat = data.get("nationality")
    if nat and not ISO2_RE.match(nat):
        r.error(f"nationality '{nat}' not ISO2 format")
    gender = data.get("gender")
    if gender and gender not in GENDERS:
        r.error(f"gender '{gender}' not in valid values")

    qid = data.get("wikidata_qid")
    if qid and not QID_RE.match(qid):
        r.error(f"wikidata_qid '{qid}' not valid QID format")

    err = validate_date(data.get("birth_date"), strict=True, field_name="birth_date")
    if err:
        r.error(err)

    for i, edu in enumerate(data.get("education", [])):
        if not edu.get("institution"):
            r.warn(f"education[{i}].institution is empty")
        for df in ["start_date", "end_date"]:
            err = validate_date(edu.get(df), strict=False, field_name=f"education[{i}].{df}")
            if err:
                r.error(err)

    for i, work in enumerate(data.get("work_experience", [])):
        if not work.get("organization"):
            r.warn(f"work_experience[{i}].organization is empty")
        if not work.get("position"):
            r.warn(f"work_experience[{i}].position is empty")
        for df in ["start_date", "end_date"]:
            err = validate_date(work.get(df), strict=False, field_name=f"work_experience[{i}].{df}")
            if err:
                r.error(err)

    for i, sa in enumerate(data.get("social_accounts", [])):
        if not sa.get("platform"):
            r.warn(f"social_accounts[{i}].platform is empty")
        elif sa["platform"] not in SOCIAL_PLATFORMS:
            r.error(f"social_accounts[{i}].platform '{sa['platform']}' not valid")
        if not sa.get("url"):
            r.warn(f"social_accounts[{i}].url is empty")
        _check_social_entry(r, i, sa, "person")

    for i, rel in enumerate(data.get("person_relationships", [])):
        if not rel.get("person_name"):
            r.warn(f"person_relationships[{i}].person_name is empty")
        rt = rel.get("relationship_type")
        if rt and rt not in PERSON_REL_TYPES:
            r.error(f"person_relationships[{i}].relationship_type '{rt}' not in valid enum")

    # --- Strict-mode person checks (ironrule escalations) ---
    if STRICT:
        top_extra = set(data.keys()) - PERSON_TOP_STRICT_ALLOW
        for k in sorted(top_extra):
            r.error(f"strict: extra top-level field '{k}' not in person schema")

        for i, p in enumerate(data.get("current_positions") or []):
            if isinstance(p, dict):
                r.error(f"strict: current_positions[{i}] is an object, expected a plain Chinese string")
            elif p is not None and not isinstance(p, str):
                r.error(f"strict: current_positions[{i}] expected string, got {type(p).__name__}")

        we_allowed = WORK_FIELDS
        for i, work in enumerate(data.get("work_experience", [])):
            extra = set(work.keys()) - we_allowed
            if extra:
                r.error(f"strict: work_experience[{i}] extra fields {sorted(extra)}")
            oid = work.get("org_id")
            if isinstance(oid, str):
                if not oid.strip():
                    r.error(f"strict: work_experience[{i}].org_id is empty string (use null)")
                elif not ORG_ID_RE.match(oid):
                    r.error(f"strict: work_experience[{i}].org_id '{oid}' invalid format")

        edu_allowed = EDU_FIELDS
        for i, edu in enumerate(data.get("education", [])):
            extra = set(edu.keys()) - edu_allowed
            if extra:
                r.error(f"strict: education[{i}] extra fields {sorted(extra)}")

        rel_allowed = REL_FIELDS
        for i, rel in enumerate(data.get("person_relationships", [])):
            if not (rel.get("relationship_type") or "").strip():
                r.error(f"strict: person_relationships[{i}].relationship_type is null/missing")
            extra = set(rel.keys()) - rel_allowed
            if extra:
                r.error(f"strict: person_relationships[{i}] extra fields {sorted(extra)}")
            rpid = rel.get("person_id")
            if isinstance(rpid, str):
                if not rpid.strip():
                    r.error(f"strict: person_relationships[{i}].person_id is empty string (use null)")
                elif rpid == pid:
                    r.error(f"strict: person_relationships[{i}] self-reference to own person_id")
                elif not PERSON_ID_RE.match(rpid):
                    r.error(f"strict: person_relationships[{i}].person_id '{rpid}' invalid format")
            nm = rel.get("person_name") or ""
            if _cjk_region_rules_apply() and nm:
                if not _has_cjk(nm):
                    r.error(f"strict: person_relationships[{i}].person_name '{nm}' has no Chinese (CJK region)")
                elif _bracket_reversed(nm):
                    r.error(f"strict: person_relationships[{i}].person_name '{nm}' bracket direction reversed (expected 中文 (English))")

    _PLACEHOLDER_PATTERNS = re.compile(
        r'^(未公开|姓名未公开|不详|未知|'
        r'配偶|长子|次子|三子|长女|次女|女儿|儿子|父亲|母亲|'
        r'[^\s]{1,2}氏[^\s]*(之子)?$|'
        r'[（(].*[)）]$|'
        r'.*[（(](?:姓名未公开|未公开|妻子|配偶|长女|次女|长子|次子|一子|一女).*$|'
        r'.*未公开.*$|'
        r'.*不详.*$)',
        re.IGNORECASE
    )

    for i, fam in enumerate(data.get("family_members", [])):
        if not fam.get("name"):
            r.error(f"family_members[{i}].name is empty (discard the entry if name is unknown)")
        elif _PLACEHOLDER_PATTERNS.match(fam.get("name", "").strip()):
            r.error(f"family_members[{i}].name '{fam['name']}' is a placeholder, not a real name — discard this entry")
        fr = fam.get("relationship")
        if not fr:
            r.error(f"family_members[{i}].relationship is empty")
        elif fr not in FAMILY_RELATIONS:
            r.error(f"family_members[{i}].relationship '{fr}' not in valid enum (expected: spouse, son, daughter, etc.)")

    for i, ps in enumerate(data.get("political_stances", [])):
        if not ps.get("topic"):
            r.warn(f"political_stances[{i}].topic is empty")
        if not ps.get("stance_content"):
            r.error(f"political_stances[{i}].stance_content is empty or using wrong field name (not 'stance')")

    for i, ach in enumerate(data.get("major_achievements", [])):
        if isinstance(ach, str):
            r.warn(f"major_achievements[{i}] is a string, expected object {{date, achievement, organization}}")
        elif not ach.get("achievement"):
            r.warn(f"major_achievements[{i}].achievement is empty")

    meta = data.get("collection_meta", {})
    err = validate_date(meta.get("collection_date"), strict=True, field_name="collection_meta.collection_date")
    if err:
        r.error(err)
    score = meta.get("completeness_score")
    if score is not None and (not isinstance(score, int) or score < 0 or score > 100):
        r.error(f"completeness_score {score} out of range [0, 100]")

    return r


# --- Single file processing ---
def process_file(fpath, is_org, fix=False, score=False, normalize=False):
    fname = os.path.basename(fpath)
    try:
        data = load_json_file(fpath)
    except json.JSONDecodeError as e:
        print(f"  PARSE ERROR: {fname}: {e}")
        return 1, 0, 0

    validate_fn = validate_org_profile if is_org else validate_person_profile
    calc_fn = calc_org_score if is_org else calc_person_score

    result = validate_fn(data, fpath)

    sq_findings = check_smart_quotes(data)
    for path, matches in sq_findings:
        result.warn(f"Unicode smart quote(s) at {path}: {matches}")

    # Validate collection_meta.quotes format
    quotes = data.get("collection_meta", {}).get("quotes")
    if quotes is not None:
        if not isinstance(quotes, list):
            result.error("collection_meta.quotes must be an array")
        else:
            for i, q in enumerate(quotes):
                if isinstance(q, str):
                    result.error(f"quotes[{i}] is a plain string, must be {{title, url}} object: {q[:80]}")
                elif isinstance(q, dict):
                    if not q.get("url"):
                        result.error(f"quotes[{i}].url is empty")
    else:
        result.warn("collection_meta.quotes is missing")

    if fix and sq_findings:
        if fix_smart_quotes(data):
            save_json_file(fpath, data)
            result.fix(f"Fixed {len(sq_findings)} smart quote occurrences")

    if normalize:
        norm_fixes = normalize_data(data, is_person=not is_org)
        if norm_fixes:
            save_json_file(fpath, data)
            for nf in norm_fixes:
                result.fix(nf)

    if score:
        new_score = calc_fn(data)
        old_score = data.get("collection_meta", {}).get("completeness_score")
        if old_score != new_score:
            if "collection_meta" not in data:
                data["collection_meta"] = {}
            data["collection_meta"]["completeness_score"] = new_score
            save_json_file(fpath, data)
            result.fix(f"completeness_score: {old_score} → {new_score}")

    if result.errors or result.warnings or result.fixes:
        status = "ERRORS" if result.errors else ("FIXES" if result.fixes else "WARNINGS")
        print(f"  {status}: {fname}")
        for e in result.errors:
            print(f"    ERR: {e}")
        for w in result.warnings:
            print(f"    WRN: {w}")
        for f in result.fixes:
            print(f"    FIX: {f}")

    return len(result.errors), len(result.warnings), len(result.fixes)


# --- Cross-reference Validation ---

def _name_tokens(value):
    """Normalized name tokens for overlap checks (accent-safe)."""
    if not value:
        return set()
    vals = decompose_name(value) if decompose_name else [value]
    out = set()
    for v in vals:
        n = normalize_name(v)
        if n:
            out.add(n)
    return out


def _names_overlap(a, b):
    """True if two name strings share a normalized token, or one CJK name
    contains the other (length >= 5). Used for ID→name consistency warnings."""
    ta, tb = _name_tokens(a), _name_tokens(b)
    if ta & tb:
        return True
    for x in ta:
        for y in tb:
            if len(x) >= 5 and len(y) >= 5 and (x in y or y in x):
                return True
    return False


def _target_names(values):
    return [v for v in (values or []) if isinstance(v, str) and v.strip()]


def validate_cross_refs(base_dir):
    """Check cross-file references: org key_people→persons, person work_experience→orgs, related_entities→registry."""
    orgs_dir = os.path.join(base_dir, "orgs")
    persons_dir = os.path.join(base_dir, "persons")
    registry_file = os.path.join(base_dir, "id_registry.json")

    errors = 0
    warnings = 0

    # Build index sets + keep data for strict identity checks
    org_ids_in_files = set()
    person_ids_in_files = set()
    registry_org_ids = set()
    registry_person_ids = set()
    org_data_map = {}      # org_id -> profile data
    person_data_map = {}   # person_id -> profile data
    org_name_map = {}      # org_id -> names/aliases
    person_name_map = {}   # person_id -> names/aliases

    if os.path.isdir(orgs_dir):
        for fpath in glob.glob(os.path.join(orgs_dir, "*.json")):
            if os.path.basename(fpath).startswith("_"):
                continue
            try:
                data = load_json_file(fpath)
                oid = data.get("org_id")
                org_ids_in_files.add(oid)
                org_data_map[oid] = data
                bi = data.get("basic_info") or {}
                org_name_map[oid] = _target_names(
                    [bi.get("name_zh"), bi.get("name_en"), bi.get("name_original")]
                    + (bi.get("aliases") or []))
            except Exception:
                pass

    if os.path.isdir(persons_dir):
        for fpath in glob.glob(os.path.join(persons_dir, "*.json")):
            if os.path.basename(fpath).startswith("_"):
                continue
            try:
                data = load_json_file(fpath)
                pid = data.get("person_id")
                person_ids_in_files.add(pid)
                person_data_map[pid] = data
                person_name_map[pid] = _target_names(
                    [data.get("name"), data.get("name_en"), data.get("name_zh")]
                    + (data.get("aliases") or []))
            except Exception:
                pass

    if os.path.exists(registry_file):
        reg = load_json_file(registry_file)
        for r in reg.get("registry", []):
            registry_org_ids.add(r.get("org_id"))
        for p in reg.get("person_registry", []):
            registry_person_ids.add(p.get("person_id"))
        # Duplicate-ID identities: same ID carrying different names is the root
        # cause of "click SpaceX -> Cisco" collisions.
        for kind, entries, idkey in [
            ("org", reg.get("registry", []), "org_id"),
            ("person", reg.get("person_registry", []), "person_id"),
        ]:
            by_id = defaultdict(list)
            for e in entries:
                i = e.get(idkey)
                if i:
                    by_id[i].append(e.get("name") or e.get("name_en") or e.get("name_zh") or "")
            for i, names in by_id.items():
                distinct = {normalize_name(n) for n in names if n}
                if len(distinct) > 1:
                    sev = "ERR" if STRICT else "WRN"
                    print(f"  {sev}: registry {kind} id '{i}' has multiple identities: {sorted(distinct)[:4]}")
                    if STRICT: errors += 1
                    else: warnings += 1

    print(f"\n=== Cross-Reference Validation ===")
    print(f"  Org files: {len(org_ids_in_files)}, Person files: {len(person_ids_in_files)}")
    print(f"  Registry orgs: {len(registry_org_ids)}, Registry persons: {len(registry_person_ids)}")

    # Check org → person references
    if os.path.isdir(orgs_dir):
        for fpath in sorted(glob.glob(os.path.join(orgs_dir, "*.json"))):
            if os.path.basename(fpath).startswith("_"):
                continue
            fname = os.path.basename(fpath)
            try:
                data = load_json_file(fpath)
            except Exception:
                continue
            for i, kp in enumerate(data.get("key_people", [])):
                pid = kp.get("person_id")
                if not pid:
                    continue
                if ORG_ID_RE.match(str(pid)):
                    print(f"  ERR: {fname} key_people[{i}].person_id '{pid}' is an ORG id")
                    errors += 1
                    continue
                if PLACEHOLDER_ID_RE.search(str(pid)):
                    print(f"  ERR: {fname} key_people[{i}].person_id '{pid}' is a placeholder id")
                    errors += 1
                    continue
                if pid not in person_ids_in_files and pid not in registry_person_ids:
                    sev = "ERR" if STRICT else "WRN"
                    print(f"  {sev}: {fname} key_people[{i}].person_id '{pid}' not found in persons/ or registry")
                    if STRICT: errors += 1
                    else: warnings += 1
                elif pid not in person_ids_in_files and pid in registry_person_ids:
                    reg_entry = next((p for p in reg.get("person_registry", []) if p.get("person_id") == pid), {})
                    if reg_entry.get("status") == "trimmed":
                        continue
                    sev = "ERR" if STRICT else "WRN"
                    print(f"  {sev}: {fname} key_people[{i}].person_id '{pid}' in registry but no profile file")
                    if STRICT: errors += 1
                    else: warnings += 1
                elif STRICT:
                    # Identity sanity check: does the bound person profile show any trace
                    # of this org (org_id or org name in work_experience)? Catches
                    # surname/fuzzy-match mis-bindings.
                    pdata = person_data_map.get(pid)
                    if pdata is not None:
                        org_names = org_name_map.get(data.get("org_id"), [])
                        hay = [((w.get("org_id") or ""), (w.get("organization") or ""))
                               for w in (pdata.get("work_experience") or [])]
                        hit = any(oid == data.get("org_id") for oid, _ in hay)
                        if not hit:
                            hit = any(x and x in nm for x in org_names for _, nm in hay)
                        if not hit:
                            print(f"  WRN(strict): {fname} key_people[{i}] '{kp.get('name')}' -> {pid}: "
                                  f"no trace of this org in person's work_experience (possible mis-binding)")
                            warnings += 1
                    ref = kp.get("name") or kp.get("name_en") or ""
                    if ref and person_name_map.get(pid) and not _names_overlap(ref, " / ".join(person_name_map[pid])):
                        print(f"  WRN(strict): {fname} key_people[{i}] '{ref}' -> {pid}: ID target name mismatch")
                        warnings += 1
            for i, re_ in enumerate(data.get("related_entities", [])):
                oid = re_.get("org_id")
                if not oid:
                    continue
                if PERSON_ID_RE.match(str(oid)):
                    print(f"  ERR: {fname} related_entities[{i}].org_id '{oid}' is a PERSON id")
                    errors += 1
                    continue
                if PLACEHOLDER_ID_RE.search(str(oid)):
                    print(f"  ERR: {fname} related_entities[{i}].org_id '{oid}' is a placeholder id")
                    errors += 1
                    continue
                if oid not in registry_org_ids:
                    if ORG_ID_RE.match(str(oid)) and str(oid)[:2].upper() != (DATASET_ISO or "").upper():
                        print(f"  WRN: {fname} related_entities[{i}].org_id '{oid}' is cross-country (not in local registry)")
                        warnings += 1
                    else:
                        print(f"  ERR: {fname} related_entities[{i}].org_id '{oid}' not in id_registry.json")
                        errors += 1
                elif oid in org_ids_in_files:
                    ref = re_.get("org_name") or re_.get("name") or ""
                    if ref and org_name_map.get(oid) and not _names_overlap(ref, " / ".join(org_name_map[oid])):
                        sev = "ERR" if STRICT else "WRN"
                        print(f"  {sev}: {fname} related_entities[{i}] '{ref}' -> {oid}: ID target name mismatch")
                        if STRICT: errors += 1
                        else: warnings += 1

    # Check person → org references
    if os.path.isdir(persons_dir):
        for fpath in sorted(glob.glob(os.path.join(persons_dir, "*.json"))):
            if os.path.basename(fpath).startswith("_"):
                continue
            fname = os.path.basename(fpath)
            try:
                data = load_json_file(fpath)
            except Exception:
                continue
            for i, we in enumerate(data.get("work_experience", [])):
                oid = we.get("org_id")
                if not oid:
                    continue
                if PERSON_ID_RE.match(str(oid)):
                    print(f"  ERR: {fname} work_experience[{i}].org_id '{oid}' is a PERSON id")
                    errors += 1
                    continue
                if PLACEHOLDER_ID_RE.search(str(oid)):
                    print(f"  ERR: {fname} work_experience[{i}].org_id '{oid}' is a placeholder id")
                    errors += 1
                    continue
                if oid not in org_ids_in_files and oid not in registry_org_ids:
                    print(f"  WRN: {fname} work_experience[{i}].org_id '{oid}' not found in orgs/ or registry")
                    warnings += 1
                elif oid in org_ids_in_files:
                    ref = we.get("organization") or we.get("org_name") or ""
                    if ref and org_name_map.get(oid) and not _names_overlap(ref, " / ".join(org_name_map[oid])):
                        sev = "ERR" if STRICT else "WRN"
                        print(f"  {sev}: {fname} work_experience[{i}] '{ref}' -> {oid}: ID target name mismatch")
                        if STRICT: errors += 1
                        else: warnings += 1
            for i, rel in enumerate(data.get("person_relationships", [])):
                pid = rel.get("person_id")
                if not pid:
                    continue
                if ORG_ID_RE.match(str(pid)):
                    print(f"  ERR: {fname} person_relationships[{i}].person_id '{pid}' is an ORG id")
                    errors += 1
                    continue
                if PLACEHOLDER_ID_RE.search(str(pid)):
                    print(f"  ERR: {fname} person_relationships[{i}].person_id '{pid}' is a placeholder id")
                    errors += 1
                    continue
                if pid not in person_ids_in_files and pid not in registry_person_ids:
                    print(f"  WRN: {fname} person_relationships[{i}].person_id '{pid}' not found")
                    warnings += 1
                elif pid in person_ids_in_files:
                    ref = rel.get("person_name") or rel.get("name") or ""
                    if ref and person_name_map.get(pid) and not _names_overlap(ref, " / ".join(person_name_map[pid])):
                        sev = "ERR" if STRICT else "WRN"
                        print(f"  {sev}: {fname} person_relationships[{i}] '{ref}' -> {pid}: ID target name mismatch")
                        if STRICT: errors += 1
                        else: warnings += 1

    # Check registry → file consistency
    for oid in registry_org_ids:
        if oid and oid not in org_ids_in_files:
            reg_entry = next((r for r in reg.get("registry", []) if r.get("org_id") == oid), {})
            status = reg_entry.get("status", "")
            if status == "profiled":
                print(f"  WRN: registry org '{oid}' status=profiled but no file in orgs/")
                warnings += 1

    for prid in registry_person_ids:
        if prid and prid not in person_ids_in_files:
            reg_entry = next((p for p in reg.get("person_registry", []) if p.get("person_id") == prid), {})
            status = reg_entry.get("status", "")
            if status in ("profiled", "listed"):
                sev = "ERR" if STRICT else "WRN"
                print(f"  {sev}: registry person '{prid}' (status={status}) has no file in persons/")
                if STRICT: errors += 1
                else: warnings += 1

    # Name-index sanity: single-character keys and stale target IDs
    nidx = os.path.join(base_dir, "_name_index.json")
    if os.path.exists(nidx):
        try:
            idx = load_json_file(nidx)
            if isinstance(idx, dict):
                single = sum(1 for k in idx if len(str(k).strip()) <= 1)
                valid_ids = (org_ids_in_files | person_ids_in_files
                             | registry_org_ids | registry_person_ids)
                stale = sum(1 for v in idx.values() if v and v not in valid_ids)
                if single:
                    sev = "ERR" if STRICT else "WRN"
                    print(f"  {sev}: _name_index.json has {single} single-character keys")
                    if STRICT: errors += 1
                    else: warnings += 1
                if stale:
                    sev = "ERR" if STRICT else "WRN"
                    print(f"  {sev}: _name_index.json has {stale} values not in profiles/registry")
                    if STRICT: errors += 1
                    else: warnings += 1
        except Exception:
            pass

    print(f"  Cross-ref errors: {errors}, warnings: {warnings}")
    return errors, warnings


def main():
    global STRICT, DATASET_ISO
    parser = argparse.ArgumentParser(description="Validate org/person JSON profiles against schema")
    parser.add_argument("output_dir", help="Output directory (e.g., output/kr/2026-04-28)")
    parser.add_argument("--fix", action="store_true", help="Auto-fix Unicode smart quotes")
    parser.add_argument("--normalize", action="store_true", help="Auto-fix enum values, date ranges, extra fields, Korean-first text")
    parser.add_argument("--score", action="store_true", help="Auto-calculate and update completeness_score")
    parser.add_argument("--strict", action="store_true", help="Data-quality gate: ironrule checks (sources, related org_id/relationship_type, key_people person_id, extra fields, empty-string IDs, self-refs) escalate to errors; cross-ref dangling refs become errors and mis-binding sanity check runs. CJK naming rules apply only to CN/HK/TW/MO datasets.")
    parser.add_argument("--type", choices=["org", "person", "all"], default="all", help="What to validate")
    parser.add_argument("--file", help="Validate a single file (relative to output_dir)")
    parser.add_argument("--cross-ref", action="store_true", help="Validate cross-file references (org↔person, registry)")
    args = parser.parse_args()

    base_dir = args.output_dir.rstrip("/\\")
    STRICT = args.strict

    # Derive dataset ISO from path (…/output/<iso>/<date>/…) for region-aware rules
    m = re.search(r'[\\/]+([a-z]{2})[\\/]+', base_dir + os.sep)
    if m:
        DATASET_ISO = m.group(1).upper()
    if STRICT:
        print(f"=== STRICT MODE (dataset ISO: {DATASET_ISO or 'unknown'}; "
              f"CJK naming rules: {'on' if _cjk_region_rules_apply() else 'off'}) ===")

    total_errors = 0
    total_warnings = 0
    total_fixes = 0
    files_checked = 0

    # Single file mode
    if args.file:
        fpath = os.path.join(base_dir, args.file) if not os.path.isabs(args.file) else args.file
        if not os.path.exists(fpath):
            print(f"File not found: {fpath}")
            return 1
        is_org = "\\orgs\\" in fpath or "/orgs/" in fpath or ORG_ID_RE.match(os.path.basename(fpath).split(".")[0])
        files_checked = 1
        errors, warnings, fixes = process_file(fpath, is_org, args.fix, args.score, args.normalize)
        total_errors = errors
        total_warnings = warnings
        total_fixes = fixes
    else:
        # Directory scan mode
        orgs_dir = os.path.join(base_dir, "orgs")
        persons_dir = os.path.join(base_dir, "persons")

        if args.type in ("org", "all") and os.path.isdir(orgs_dir):
            print(f"\n=== Validating Org Profiles ({orgs_dir}) ===")
            for fpath in sorted(glob.glob(os.path.join(orgs_dir, "*.json"))):
                if os.path.basename(fpath).startswith("_"):
                    continue
                files_checked += 1
                e, w, f = process_file(fpath, True, args.fix, args.score, args.normalize)
                total_errors += e
                total_warnings += w
                total_fixes += f

        if args.type in ("person", "all") and os.path.isdir(persons_dir):
            print(f"\n=== Validating Person Profiles ({persons_dir}) ===")
            for fpath in sorted(glob.glob(os.path.join(persons_dir, "*.json"))):
                if os.path.basename(fpath).startswith("_"):
                    continue
                files_checked += 1
                e, w, f = process_file(fpath, False, args.fix, args.score, args.normalize)
                total_errors += e
                total_warnings += w
                total_fixes += f

    print(f"\n=== Summary ===")
    print(f"  Files checked: {files_checked}")
    print(f"  Errors: {total_errors}")
    print(f"  Warnings: {total_warnings}")
    if args.fix or args.score:
        print(f"  Auto-fixes: {total_fixes}")

    # Cross-reference validation
    if args.cross_ref and not args.file:
        cr_errors, cr_warnings = validate_cross_refs(base_dir)
        total_errors += cr_errors
        total_warnings += cr_warnings

    return 1 if total_errors > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
