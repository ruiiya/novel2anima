"""Validate exported prompts against concept_terms/concept_rules/mutex + prose support.
Usage: python scripts/concept_validate.py exports/<album>/<rev>
"""
import sqlite3, re, sys, json, glob, os, collections

DB = 'database/data/novel2anima.db'
con = sqlite3.connect(DB); con.row_factory = sqlite3.Row

def norm(x):
    return re.sub(r'\s+', ' ', re.sub(r'\(|\)', '', x.strip().lower().replace('_', ' ')))

terms = {}
for r in con.execute('select concept_id, term from concept_terms'):
    terms.setdefault(norm(r['term']), set()).add(r['concept_id'])
concepts = {r['id']: dict(r) for r in con.execute('select * from concepts')}
rules = collections.defaultdict(list)
for r in con.execute('select * from concept_rules'):
    rules[r['concept_id']].append(dict(r))

# Explicit act tags: prose must show the act. Mode/state tags (rough sex,
# penis, pussy, breasts, nipples, sex, group sex, oral, fellatio) are exempt.
ACT_TAGS = {
    'pulling hair', 'breast squeeze', 'spanking', 'slapping',
    'pinching nipple', 'nipple pull', 'head grab', 'wrist pin', 'grabbing hips',
    'hair', 'hair pulling', 'fisting', 'anal', 'anus', 'double anal', 'double penetration',
    'creampie', 'cum', 'cum inflation', 'cum overflow', 'cum in mouth',
    'cum on face', 'cum on breasts', 'bukkake', 'deepthroat', 'throat bulge',
    'groping', 'torso grab',
}
SYN = {
    'penis': ['cock', 'shaft'], 'pussy': ['cunt', 'hole', 'pussy'], 'cum': ['cum', 'creampie', 'fill'],
    'breasts': ['breast'], 'nipples': ['nipple', 'breast'],
    'spanking': ['spank'], 'slapping': ['slap'], 'hair': ['hair', 'braid'],
    'pulling hair': ['hair', 'braid', 'twintails'], 'hair pulling': ['hair', 'braid', 'twintails'], 'breast squeeze': ['breast', 'crush'],
    'grabbing hips': ['hip', 'waist'], 'head grab': ['head'],
    'pinching nipple': ['nipple'], 'nipple pull': ['nipple'],
    'wrist pin': ['wrist', 'pinned'], 'fisting': ['fist'], 'anal': ['ass', 'hole'],
    'anus': ['ass'], 'double anal': ['ass'], 'double penetration': ['penetrat', 'cock', 'hole', 'ass and pussy'],
    'throat bulge': ['throat'], 'cum inflation': ['cum', 'bulg'],
    'cum overflow': ['cum'], 'cum in mouth': ['cum', 'mouth'], 'cum on face': ['cum', 'face'],
    'cum on breasts': ['cum', 'breast'], 'bukkake': ['cum'],
    'creampie': ['creampie', 'cum'], 'rough sex': ['pound', 'slam', 'ram', 'hammer', 'brutal', 'hard', 'raw', 'wrecked'],
    'sex': ['fuck', 'pound', 'slam', 'ram', 'hammer', 'driv', 'penetrat', 'thrust', 'ream'],
    'group sex': ['men', 'two', 'three', 'spitroast', 'bukkake', 'double', 'crowd'],
    'oral': ['mouth', 'lick', 'tongue'], 'fellatio': ['cock', 'shaft', 'mouth', 'throat'],
    'deepthroat': ['throat', 'deep'], 'groping': ['breast', 'grop'], 'torso grab': ['hand', 'torso'],
}

def prose_supported(tag, prose):
    if tag not in ACT_TAGS:
        return True
    opts = SYN.get(tag, [tag.split()[0]])
    return any(o in prose for o in opts)

problems = collections.Counter(); examples = collections.defaultdict(list)
shot_count = 0
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'prompts', '*.jsonl'))):
    for line in open(f, encoding='utf-8'):
        if not line.strip():
            continue
        rec = json.loads(line)
        k = rec['shot_key']
        lines = rec['prompt'].splitlines()
        tags = [norm(t) for t in lines[0].split(',') if t.strip()]
        prose = norm(' '.join(lines[1:]))
        shot_count += 1
        present = {}
        for t in tags:
            for cid in terms.get(t, ()):
                present.setdefault(cid, set()).add(t)
        groups = collections.defaultdict(list)
        for cid in present:
            if concepts[cid]['mutex_group']:
                groups[concepts[cid]['mutex_group']].append(concepts[cid]['key'])
        for g, ks in groups.items():
            if len(ks) > 1:
                p = 'MUTEX:' + g + ':' + '+'.join(sorted(set(ks))); problems[p] += 1; examples[p].append(k)
        for cid in present:
            for r in rules.get(cid, []):
                rel, tk, ck = r['relation'], r['target_ref'], concepts[cid]['key']
                if rel == 'SUGGESTS':
                    continue
                if rel == 'REQUIRES_ANY':
                    if not any(o in tags for o in (norm(x) for x in tk.split('|'))):
                        p = 'REQ_ANY:' + ck + ':' + tk; problems[p] += 1; examples[p].append(k)
                elif r['target_kind'] == 'CONCEPT':
                    row = con.execute('select id from concepts where key=?', (tk,)).fetchone()
                    hit = ({row[0]} & set(present)) if row else set()
                    if rel == 'CONFLICTS' and hit:
                        p = 'CONFLICT:' + ck + ':' + tk; problems[p] += 1; examples[p].append(k)
                    if rel in ('REQUIRES', 'IMPLIES') and not hit:
                        p = rel + ':' + ck + ':' + tk; problems[p] += 1; examples[p].append(k)
                elif r['target_kind'] == 'TAG':
                    hit = norm(tk) in tags
                    if rel == 'CONFLICTS' and hit:
                        p = 'CONFLICT:' + ck + ':tag ' + tk; problems[p] += 1; examples[p].append(k)
                    if rel in ('REQUIRES', 'IMPLIES') and not hit:
                        p = rel + ':' + ck + ':tag ' + tk; problems[p] += 1; examples[p].append(k)
        for t in tags:
            if (t in terms or t in ACT_TAGS) and not prose_supported(t, prose):
                p = 'PROSE_MISSING:' + t; problems[p] += 1; examples[p].append(k)

print('shots', shot_count)
if not problems:
    print('CLEAN')
for p, n in problems.most_common():
    print(f'[{n}] {p}  {",".join(examples[p][:6])}')
