"""Validate exported prompts against the concept catalog.

Checks
------
- concept mutex_group conflicts
- reviewed concept rules (REQUIRES / REQUIRES_ANY / IMPLIES / CONFLICTS), with
  --include-suggested available for corpus-derived SUGGESTED rules and
  --min-severity filtering rule severity
- concept metadata: actor_min / actor_max (from actor tags), requires_penis
  and basic nsfw_level consistency
- prose support for act/pose/foreplay/hand-action tags (token + stem match,
  not substring), plus a small reverse check for explicit prose words whose
  tags are missing

Usage
-----
    python scripts/concept_validate.py [-h] [--db PATH] [--include-suggested]
                                      [--min-severity {error,warn,info}]
                                      INPUT [INPUT ...]

INPUT can be an export revision dir (prompts/*.jsonl), an album name under
sources/, or an album dir containing shots/*.prompt.txt. The DB is opened
read-only. Prints shots N then either CLEAN (exit 0) or the problems (exit 1).
"""
import argparse
import collections
import glob
import json
import os
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / 'database' / 'data' / 'novel2anima.db'

_WEIGHT_RE = re.compile(r'\s*:\s*-?\d+(?:\.\d+)?\s*$')
_WORD_RE = re.compile(r'[a-z0-9]+')
_ACTOR_RE = re.compile(r'(\d+)\s*(girl|boy)s?')

SEVERITY_RANK = {'info': 0, 'warn': 1, 'error': 2}
SAFETY_RANK = {'safe': 0, 'sensitive': 1, 'nsfw': 2, 'explicit': 3}

# Concept categories whose tags must have textual support in the prose line.
PROSE_CATEGORIES = frozenset({
    'POSE', 'SEX_ACT', 'FOREPLAY', 'HAND_ACTION', 'ACTION', 'SOLO_SEXUAL',
})

# Broad mode/state tags are intentionally exempt from prose support checks.
PROSE_EXEMPT_TAGS = frozenset({
    'rough sex', 'penis', 'pussy', 'breasts', 'nipples',
    'sex', 'group sex', 'oral', 'fellatio',
})
# Non-act concepts that are visual states or scene context rather than actions.
PROSE_EXEMPT_CONCEPTS = frozenset({'assisted_exposure', 'public_sex'})

# Explicit act tags kept from the original validator (also catches tags that
# are not mapped in concept_terms, e.g. "wrist pin").
LEGACY_ACT_TAGS = frozenset({
    'pulling hair', 'breast squeeze', 'spanking', 'slapping',
    'pinching nipple', 'nipple pull', 'head grab', 'wrist pin', 'grabbing hips',
    'hair', 'hair pulling', 'fisting', 'anal', 'anus', 'double anal', 'double penetration',
    'creampie', 'cum', 'cum inflation', 'cum overflow', 'cum in mouth',
    'cum on face', 'cum on breasts', 'bukkake', 'deepthroat', 'throat bulge',
    'groping', 'torso grab',
})

# Tag-specific prose synonyms (kept separate from concept-level synonyms).
SYN = {
    'pulling hair': ('hair', 'braid', 'twintails', 'ponytail', 'hair pull'),
    'hair pulling': ('hair', 'braid', 'twintails', 'ponytail', 'hair pull'),
    'hair': ('hair', 'braid'),
    'breast squeeze': ('breast', 'crush', 'squeez'),
    'spanking': ('spank',),
    'slapping': ('slap',),
    'grabbing hips': ('hip', 'waist'),
    'head grab': ('head',),
    'pinching nipple': ('nipple',),
    'nipple pull': ('nipple',),
    'wrist pin': ('wrist', 'pinned'),
    'fisting': ('fist',),
    'anal': ('ass', 'hole'),
    'anus': ('ass',),
    'double anal': ('ass',),
    'double penetration': ('penetrat', 'cock', 'hole', 'ass and pussy'),
    'throat bulge': ('throat',),
    'cum inflation': ('cum', 'bulg'),
    'cum overflow': ('cum',),
    'cum in mouth': ('cum', 'mouth'),
    'cum on face': ('cum', 'face'),
    'cum on breasts': ('cum', 'breast'),
    'bukkake': ('cum',),
    'creampie': ('creampie', 'cum'),
    'groping': ('breast', 'grop', 'squeez'),
    'torso grab': ('hand', 'torso'),
    'deepthroat': ('throat', 'deep', 'gag'),
    'thrusting': ('thrust', 'push', 'drive', 'pound', 'slam', 'ram', 'penetrat',
                  'sink', 'take', 'fill', 'fuck', 'ride', 'hip', 'move'),
    'orgasm': ('orgasm', 'come', 'comes', 'climax', 'shake', 'trembl', 'convuls'),
}

# Concept-level prose synonyms (keyed by concepts.key) for idioms that the
# generic label/term words do not catch well.
CONCEPT_SYN = {
    'thrusting': ('thrust', 'push', 'drive', 'pound', 'slam', 'ram', 'penetrat',
                  'sink', 'take', 'fill', 'fuck', 'ride', 'hip', 'move',
                  'go', 'keep', 'continue', 'stop', 'slow', 'jerk', 'shake', 'spank',
                  'turn', 'pass', 'between', 'hole', 'inside', 'body', 'mouth'),
    'cowgirl_position': ('cowgirl', 'girl on top', 'straddl', 'ride', 'riding',
                         'lap', 'sink', 'kneels over', 'over him', 'sits upright',
                         'sits on', 'squat'),
    'reverse_cowgirl': ('reverse cowgirl', 'back to him', 'back to his',
                        'facing away', 'reverse', 'sits upright with her back'),
    'reverse_upright_straddle': ('back to him', 'back to his', 'facing away',
                                 'reverse', 'sits upright with her back'),
    'reverse_squatting_cowgirl_position': ('squats facing away', 'squats',
                                            'back to him', 'facing away', 'reverse'),
    'upright_straddle': ('sits upright', 'upright', 'straddl', 'lap'),
    'squatting_cowgirl_position': ('squat', 'cowgirl', 'over him', 'sits over'),
    'standing_missionary': ('standing', 'lift', 'against', 'holds her', 'pinned'),
    'standing_sex': ('standing', 'against', 'lift', 'holds her', 'legs up',
                     'wheelbarrow', 'carry', 'pinned'),
    'standing': ('stand', 'stays still', 'still', 'upright', 'on her feet'),
    'wheelbarrow': ('wheelbarrow', 'holds her legs', 'legs up', 'hands on'),
    'boy_on_top': ('on top', 'above her', 'over her', 'him on top'),
    'missionary': ('missionary', 'on her back', 'on top', 'legs up', 'him on top'),
    'on_side_missionary': ('on her side', 'on side', 'side', 'lifted leg',
                           'leg lifted'),
    'on_side': ('on her side', 'on side', 'side'),
    'sex_from_front': ('on her back', 'knees up', 'laid back', 'on back', 'front'),
    'prone_bone': ('prone', 'flat on', 'from behind', 'on her stomach', 'face down'),
    'spitroast': ('spitroast', 'spit roast', 'in her mouth', 'from behind',
                  'mouth', 'two men', 'both ends', 'filled at both', 'turn her over'),
    'reverse_spitroast': ('reverse spitroast', 'spitroast', 'spit roast',
                          'in her mouth', 'from behind', 'mouth', 'both ends',
                          'filled at both', 'turn her over'),
    'triple_penetration': ('three men', 'triple', 'all at once', 'at once',
                           'three', 'all three', 'fill her', 'mouth and',
                           'each hole', 'a third', 'third', 'man in each'),
    'double_penetration': ('double penetration', 'double', 'two men', 'two cocks',
                           'ass and pussy', 'both holes'),
    'orgasm': ('orgasm', 'come', 'comes', 'climax', 'shake', 'trembl', 'convuls'),
    'lying': ('lie', 'lies', 'lying', 'lay', 'laid', 'on the boards', 'on the tiles',
              'body on', 'nude body'),
    'lying_on_back': ('on back', 'on her back', 'back', 'laid back', 'turned onto her back'),
    'public_sex': ('public', 'crowd', 'market', 'street', 'stall', 'onlooker',
                   'watcher', 'noise', 'people', 'outside', 'open'),
    'kneeling': ('kneel', 'knee', 'on her knees', 'down', 'pulled her down',
                 'pulled down', 'gags'),
    'on_all_fours': ('all fours', 'on hands', 'hands and knees', 'knees'),
    'leaning_forward': ('bent over', 'bend', 'bends', 'bending', 'lean', 'forward', 'bent'),
    'mind_break': ('mind', 'break', 'silly', 'empty', 'broken', 'blank'),
    'irrumatio': ('irrumatio', 'gag', 'throat', 'mouth'),
    'bukkake': ('bukkake', 'cum'),
}

STOPWORDS = frozenset({
    'a', 'an', 'the', 'and', 'or', 'but', 'of', 'in', 'on', 'at', 'to', 'for',
    'with', 'from', 'by', 'as', 'is', 'are', 'was', 'were', 'be', 'been',
    'being', 'it', 'its', 'this', 'that', 'these', 'those', 'he', 'she', 'her',
    'hers', 'his', 'him', 'they', 'them', 'their', 'we', 'our', 'you', 'your',
    'i', 'me', 'my', 'not', 'no', 'do', 'does', 'did', 'has', 'have', 'had',
    'will', 'would', 'can', 'could', 'should', 'into', 'onto', 'over', 'under',
    'up', 'down', 'out', 'off', 'about', 'than', 'then', 'so', 'if', 'while',
    'when', 'where', 'who', 'which', 'what', 'how', 'all', 'any', 'some', 'each',
    'every', 'one', 'position', 'pose', 'style', 'view', 'sex', 'girl', 'girls',
    'boy', 'boys', 'man', 'men', 'woman', 'women', 'male', 'female',
})

_IRREGULAR_ROOTS = {
    'lying': 'lie', 'lies': 'lie', 'lain': 'lie',
    'coming': 'come', 'goes': 'go', 'going': 'go', 'being': 'be',
}
_ROOT_CACHE = {}


def norm(x):
    s = str(x).strip().lower().replace('_', ' ')
    s = re.sub(r'\(|\)', '', s)
    s = _WEIGHT_RE.sub('', s)
    return re.sub(r'\s+', ' ', s).strip()


def word_roots(word):
    cached = _ROOT_CACHE.get(word)
    if cached is not None:
        return cached
    out = {word}
    if word in _IRREGULAR_ROOTS:
        out.add(_IRREGULAR_ROOTS[word])
    if len(word) > 3:
        if word.endswith('ies') and len(word) > 4:
            out.add(word[:-3] + 'y')
        if word.endswith('es'):
            out.add(word[:-2])
            out.add(word[:-1])
        if word.endswith('s') and not word.endswith('ss'):
            out.add(word[:-1])
        if word.endswith('ing') and len(word) > 4:
            base = word[:-3]
            out.add(base)
            if len(base) >= 2 and base[-1] == base[-2] and base[-1] not in 'lsz':
                out.add(base[:-1])
            out.add(base + 'e')
        if word.endswith('ed') and len(word) > 3:
            base = word[:-2]
            out.add(base)
            if len(base) >= 2 and base[-1] == base[-2] and base[-1] not in 'lsz':
                out.add(base[:-1])
            out.add(base + 'e')
        if word.endswith('ation') and len(word) > 6:
            out.add(word[:-5])
        elif word.endswith('ion') and len(word) > 4:
            out.add(word[:-3])
            out.add(word[:-3] + 'e')
        if word.endswith('er') and len(word) > 4:
            out.add(word[:-2])
    frozen = frozenset(w for w in out if w)
    _ROOT_CACHE[word] = frozen
    return frozen


def _phrase_roots(phrase, roots):
    for w in _WORD_RE.findall(norm(phrase)):
        if len(w) < 2 or w.isdigit() or w in STOPWORDS:
            continue
        roots.update(word_roots(w))


@dataclass(frozen=True)
class Concept:
    id: str
    key: str
    category: str
    label_en: str
    nsfw_level: str
    actor_min: int
    actor_max: object
    requires_penis: bool
    mutex_group: object


@dataclass
class Catalog:
    concepts: dict
    key_to_id: dict
    terms: dict
    terms_by_concept: dict
    rules: dict
    prose_specs: dict
    include_suggested: bool = False
    min_severity: str = 'warn'


def load_catalog(db_path, include_suggested=False, min_severity='warn'):
    uri = 'file:' + Path(db_path).resolve().as_posix() + '?mode=ro'
    min_rank = SEVERITY_RANK[min_severity]
    con = sqlite3.connect(uri, uri=True)
    try:
        con.execute('PRAGMA query_only=ON')
        concepts = {}
        for row in con.execute(
                'SELECT id, key, category, label_en, nsfw_level, actor_min, actor_max, '
                'requires_penis, mutex_group FROM concepts'):
            concepts[row[0]] = Concept(
                id=row[0], key=row[1], category=row[2] or '', label_en=row[3] or '',
                nsfw_level=(row[4] or '').lower(), actor_min=row[5] or 0,
                actor_max=row[6], requires_penis=bool(row[7]), mutex_group=row[8] or None)
        key_to_id = {c.key: cid for cid, c in concepts.items()}

        terms = collections.defaultdict(set)
        terms_by_concept = collections.defaultdict(list)
        for concept_id, term in con.execute('SELECT concept_id, term FROM concept_terms'):
            n = norm(term)
            if not n:
                continue
            terms[n].add(concept_id)
            terms_by_concept[concept_id].append(n)

        rules = collections.defaultdict(list)
        review_clause = '' if include_suggested else "WHERE review = 'REVIEWED'"
        for (concept_id, relation, target_kind, target_ref, severity, review) in con.execute(
                'SELECT concept_id, relation, target_kind, target_ref, severity, review '
                f'FROM concept_rules {review_clause}'):
            if relation == 'SUGGESTS':
                continue
            sev = (severity or 'warn').lower()
            if SEVERITY_RANK.get(sev, 1) < min_rank:
                continue
            alts = [a.strip() for a in target_ref.split('|') if a.strip()]
            if target_kind == 'CONCEPT':
                if relation == 'REQUIRES_ANY':
                    value = tuple(key_to_id.get(a) for a in alts)
                else:
                    value = key_to_id.get(target_ref)
            else:
                if relation == 'REQUIRES_ANY':
                    value = tuple(norm(a) for a in alts)
                else:
                    value = norm(target_ref)
            rules[concept_id].append((relation, target_kind, target_ref, value, sev))
    finally:
        con.close()

    return Catalog(
        concepts=concepts, key_to_id=key_to_id, terms=dict(terms),
        terms_by_concept=dict(terms_by_concept), rules=dict(rules),
        prose_specs={}, include_suggested=include_suggested,
        min_severity=min_severity)


def prose_spec_for(tag, catalog):
    if tag in catalog.prose_specs:
        return catalog.prose_specs[tag]
    if tag in PROSE_EXEMPT_TAGS:
        catalog.prose_specs[tag] = None
        return None
    relevant = [cid for cid in catalog.terms.get(tag, ())
                if catalog.concepts[cid].category in PROSE_CATEGORIES
                and catalog.concepts[cid].key not in PROSE_EXEMPT_CONCEPTS]
    if not relevant and tag not in LEGACY_ACT_TAGS:
        catalog.prose_specs[tag] = None
        return None
    roots = set()
    _phrase_roots(tag, roots)
    for cid in relevant:
        ci = catalog.concepts[cid]
        _phrase_roots(ci.label_en, roots)
        for term in catalog.terms_by_concept.get(cid, ()):
            _phrase_roots(term, roots)
        for syn in CONCEPT_SYN.get(ci.key, ()):
            _phrase_roots(syn, roots)
    for syn in SYN.get(tag, ()):
        _phrase_roots(syn, roots)
    if not roots:
        roots.update(word_roots(norm(tag)))
    spec = frozenset(roots)
    catalog.prose_specs[tag] = spec
    return spec


def resolve_inputs(inputs):
    """Yield (label, shot_key, prompt_text) for each shot."""
    for raw in inputs:
        p = Path(raw)
        if not p.exists() and (ROOT / 'sources' / raw).exists():
            p = ROOT / 'sources' / raw
        if not p.exists():
            raise SystemExit(f'Input not found: {raw}')
        if (p / 'prompts').is_dir():
            label = f'{p.parent.name}/{p.name}'
            files = sorted(glob.glob(str(p / 'prompts' / '*.jsonl')))
            for f in files:
                with open(f, encoding='utf-8') as fh:
                    for line in fh:
                        if not line.strip():
                            continue
                        rec = json.loads(line)
                        yield label, rec['shot_key'], rec['prompt']
        elif (p / 'shots').is_dir():
            for f in sorted(glob.glob(str(p / 'shots' / '*.prompt.txt'))):
                shot_key = os.path.basename(f).split('.')[0]
                with open(f, encoding='utf-8') as fh:
                    yield p.name, shot_key, fh.read()
        else:
            raise SystemExit(f'Not an export dir or album dir: {raw}')


def _actor_total(tag_set):
    girls = boys = 0
    for tag in tag_set:
        m = _ACTOR_RE.fullmatch(tag)
        if m:
            if m.group(2) == 'girl':
                girls += int(m.group(1))
            else:
                boys += int(m.group(1))
    if 'multiple girls' in tag_set:
        girls = max(girls, 3)
    if 'multiple boys' in tag_set:
        boys = max(boys, 3)
    total = girls + boys
    if total == 0 and 'solo' in tag_set:
        total = 1
    return total


def validate_prompt(prompt, catalog):
    lines = prompt.splitlines()
    tags = [norm(t) for t in lines[0].split(',') if t.strip()] if lines else []
    tag_set = set(tags)
    prose_norm = norm(' '.join(lines[1:]))
    prose_roots = set()
    for w in _WORD_RE.findall(prose_norm):
        prose_roots.update(word_roots(w))

    concepts = catalog.concepts
    present = {}
    for t in tags:
        for cid in catalog.terms.get(t, ()):
            present.setdefault(cid, set()).add(t)
    present_ids = set(present)
    problems = []

    # mutex groups
    groups = collections.defaultdict(list)
    for cid in present:
        mutex = concepts[cid].mutex_group
        if mutex:
            groups[mutex].append(concepts[cid].key)
    for g, ks in groups.items():
        if len(ks) > 1:
            problems.append(('error', 'MUTEX:' + g + ':' + '+'.join(sorted(set(ks)))))

    # rules
    for cid in present:
        key = concepts[cid].key
        for relation, target_kind, target_ref, value, sev in catalog.rules.get(cid, ()):
            if relation == 'REQUIRES_ANY':
                if target_kind == 'CONCEPT':
                    hit = any(tid is not None and tid in present_ids for tid in value)
                else:
                    hit = any(t in tag_set for t in value)
                if not hit:
                    problems.append((sev, 'REQ_ANY:' + key + ':' + target_ref))
                continue
            if target_kind == 'CONCEPT':
                hit = value is not None and value in present_ids
            else:
                hit = value in tag_set
            if relation == 'CONFLICTS' and hit:
                suffix = target_ref if target_kind == 'CONCEPT' else 'tag ' + target_ref
                problems.append((sev, 'CONFLICT:' + key + ':' + suffix))
            elif relation in ('REQUIRES', 'IMPLIES') and not hit:
                suffix = target_ref if target_kind == 'CONCEPT' else 'tag ' + target_ref
                problems.append((sev, relation + ':' + key + ':' + suffix))

    # metadata: actors, penis, basic nsfw safety consistency
    actor_total = _actor_total(tag_set)
    has_penis = bool(re.search(r'(?:^|\s)(?:penis|cock|erection|phallus)(?:\s|$)', ' '.join(tags)))
    if not has_penis:
        penis_cid = catalog.key_to_id.get('penis')
        has_penis = penis_cid in present_ids
    safety_levels = [SAFETY_RANK[t] for t in tag_set if t in SAFETY_RANK]
    prompt_safety = max(safety_levels) if safety_levels else None
    for cid in present:
        ci = concepts[cid]
        if ci.actor_min and actor_total and actor_total < ci.actor_min:
            problems.append(('error', f'ACTOR_MIN:{ci.key}:need {ci.actor_min} got {actor_total}'))
        if ci.actor_max is not None and actor_total and actor_total > ci.actor_max:
            problems.append(('error', f'ACTOR_MAX:{ci.key}:max {ci.actor_max} got {actor_total}'))
        if ci.requires_penis and not has_penis:
            problems.append(('error', 'REQUIRES_PENIS:' + ci.key))
        if prompt_safety is not None:
            lvl = SAFETY_RANK.get(ci.nsfw_level)
            if lvl is not None:
                if prompt_safety == 0 and lvl > 0:
                    problems.append(('error', f'NSFW_LEVEL:{ci.key}:needs {ci.nsfw_level} got safe'))
                elif lvl == 3 and prompt_safety < 3 and ci.category in (
                        'SEX_ACT', 'FOREPLAY', 'SOLO_SEXUAL'):
                    got = next((k for k, v in SAFETY_RANK.items() if v == prompt_safety), 'unknown')
                    problems.append(('error', f'NSFW_LEVEL:{ci.key}:needs explicit got {got}'))

    # prose support for act/pose tags
    for t in tag_set:
        spec = prose_spec_for(t, catalog)
        if spec is not None and prose_roots.isdisjoint(spec):
            problems.append(('error', 'PROSE_MISSING:' + t))

    # reverse check: high-confidence explicit prose terms must exist in tags
    reverse_checks = (
        (re.compile(r'\b(?:cock|penis|shaft)s?\b'), ('penis', 'cock', 'erection', 'phallus')),
        (re.compile(r'\b(?:creampie|cream pie)s?\b'), ('creampie',)),
        (re.compile(r'\bcum(?:shot)?s?\b'), ('cum', 'creampie', 'bukkake', 'facial')),
        (re.compile(r'\bpussy\b'), ('pussy', 'cunt', 'vagina')),
        (re.compile(r'\bspitroast(?:ed|ing)?\b'), ('spitroast',)),
        (re.compile(r'\bwheelbarrow\b'), ('wheelbarrow',)),
        (re.compile(r'\bspank(?:ed|ing|s)?\b'), ('spank',)),
        (re.compile(r'\bdeepthroat(?:ed|ing)?\b'), ('deepthroat',)),
    )
    for regex, expected in reverse_checks:
        if not regex.search(prose_norm):
            continue
        if any(re.search(r'(?:^|\s)(?:' + '|'.join(re.escape(e) for e in expected) + r')', t)
               for t in tags):
            continue
        problems.append(('error', 'PROSE_TAG_MISSING:' + expected[0]))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description='Validate prompts against concept catalog (read-only DB)')
    parser.add_argument('--db', type=Path, default=Path(os.environ.get('N2A_DB', DEFAULT_DB)))
    parser.add_argument('--include-suggested', action='store_true',
                        help='include unreviewed SUGGESTED rules from concept_rules')
    parser.add_argument('--min-severity', choices=('error', 'warn', 'info'), default='warn',
                        help='minimum rule severity to report (default: warn)')
    parser.add_argument('inputs', nargs='+', help='Export revision dir, album name, or album dir')
    args = parser.parse_args(argv)
    catalog = load_catalog(args.db, include_suggested=args.include_suggested,
                           min_severity=args.min_severity)
    problems = collections.Counter()
    examples = collections.defaultdict(list)
    shot_count = 0
    for label, shot_key, prompt in resolve_inputs(args.inputs):
        shot_count += 1
        for sev, msg in validate_prompt(prompt, catalog):
            key = (sev, msg)
            problems[key] += 1
            if len(examples[key]) < 6:
                examples[key].append(f'{label}:{shot_key}')
    print('shots', shot_count)
    if not problems:
        print('CLEAN')
    ordered = sorted(problems.items(),
                     key=lambda kv: (-SEVERITY_RANK.get(kv[0][0], 0), -kv[1], kv[0][1]))
    for (sev, msg), n in ordered:
        print(f'[{n}] [{sev.upper()}] {msg}  {",".join(examples[(sev, msg)])}')
    return 1 if problems else 0


if __name__ == '__main__':
    raise SystemExit(main())
