#!/usr/bin/env python3
"""Import Civitai prompt corpus + concept catalog (metadata-only).

Luồng:
  1. import-lexicon   : database/collect/concept_lexicon.json -> concepts/terms/patterns/rules
  2. import-corpus    : database/imports/civitai/**/images.jsonl -> prompt_corpus
  3. derive           : match concept, ghi evidence, co-occurrence, candidate, rule gợi ý
  4. report           : thống kê phục vụ duyệt catalog

Hợp đồng: docs/novel2anima/CONCEPT_CATALOG.md
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import itertools
import json
import re
import sqlite3
import sys
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROJECT_ROOT = ROOT.parent
sys.path.insert(0, str(HERE))

from n2m_db import apply_migrations, connect  # noqa: E402
from anima_prompt_parse import (  # noqa: E402
    is_meta_tag, normalize_term, parse_prompt, subject_counts,
)

DEFAULT_DB = ROOT / 'data' / 'novel2anima.db'
DEFAULT_LEXICON = ROOT / 'collect' / 'concept_lexicon.json'
DEFAULT_CORPUS = ROOT / 'imports' / 'civitai'
SOURCE_ID = 'civitai'
SUBJECT_TAG_RE = re.compile(r'^(\d+|multiple)\s*(girl|boy|other)s?$|^solo( focus)?$', re.I)
NOISE_TAGS = {
    '1girl', '1boy', '2girls', '2boys', 'solo', 'solo focus', 'multiple girls', 'multiple boys',
    'hetero', 'yuri', 'yaoi', 'male focus', 'female focus', 'abs', 'simple background',
    'white background', 'transparent background', 'character name', 'artist name',
    'adult woman', 'adult male', 'mature female', 'mature male', 'realistic', 'photorealistic',
    'sexy', 'striped', 'real skin',
}
CONFLICT_TAGS = {'solo', 'clothed', 'sex', 'penis', 'pussy', 'cum'}
TAG_PREFIX_TERMS = {
    'holding', 'grabbing', 'kissing', 'licking', 'sucking', 'riding', 'spreading',
    'pulling', 'pushing', 'stroking', 'lifting', 'carrying', 'patting', 'touching',
    'fucking', 'thrusting', 'grinding', 'hugging', 'biting', 'choking',
    'spanking', 'groping', 'pinching', 'rubbing', 'slapping', 'teasing', 'undressing',
}
CANDIDATE_HINT_RE = re.compile(
    r'\b(?:sex|fuck|cum|penis(?:es)?|pussy|anus|oral|kiss|lick|suck|ride|spread|squirt|'
    r'bondage|rope|dildo|vibrator|grind|hump|thrust|stroke|grab|grope|pinch|pull|push|bite|'
    r'choke|spank|insert|penetrat|masturbat|ejaculat|orgasm|climax|undress|strip|expose|'
    r'tease|lactat|pregnan|moan|trembl|arch)\w*\b', re.I)
CLOTHING_RE = re.compile(
    r'\b(?:boots?|skirts?|shirts?|pants?|thighhighs?|dress(?:es)?|bras?|panties|socks?|'
    r'gloves?|hats?|armou?r|breastplate|piercings?|chains?|jewelry|earrings?|necklace|'
    r'ribbons?|bows?|uniform|swimsuit|bikini|lingerie|ahoge|ponytail|braid|twintails?|'
    r'sleeves?|detached sleeves|chokers?)\b', re.I)
PARAM_KEYS = (
    'sampler', 'steps', 'cfgScale', 'seed', 'scheduler', 'clipSkip', 'denoisingStrength',
    'Size', 'width', 'height', 'Model', 'models', 'resources', 'civitaiResources', 'comfy',
    'vae', 'vaes', 'baseModel',
)
VERB_RE = re.compile(
    r'\b(?:thrust\w*|suck\w*|lick\w*|rub\w*|kiss\w*|rid(?:e|es|ing)|grab\w*|push\w*|pull\w*|'
    r'spread\w*|insert\w*|penetrat\w*|fuck\w*|strok\w*|grind\w*|bit(?:e|es|ing)|moan\w*|'
    r'squirt\w*|cum\w*|wrap\w*|bounc\w*|arch\w*|trembl\w*)\b', re.I)
BODY_RE = re.compile(
    r'\b(?:cock|penis|pussy|vulva|breasts?|nipples?|thighs?|hips?|ass|anus|mouth|face|hair|'
    r'tongue|fingers?|hands?|legs?|clit\w*|stomach|belly|cheeks?)\b', re.I)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha(value: str) -> str:
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def js(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def read_lexicon(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data.get('concepts'), list):
        raise ValueError('Lexicon must contain a concepts array')
    return data


def ensure_sources(con) -> None:
    con.execute('''INSERT OR IGNORE INTO source_registry(id,name,kind,license_label,usage_notes)
                   VALUES('curated','Novel2Anima curated knowledge','local',
                          'Original project data','Curated concept lexicon and rules.')''')
    con.execute('''INSERT OR IGNORE INTO source_registry(id,name,kind,license_label,usage_notes)
                   VALUES('civitai','Civitai user-generated image prompts','api',
                          'Civitai terms + uploader rights; prompts are user content, images not stored',
                          'Metadata-only: prompt/params/model refs. No image download.')''')
    con.commit()


def start_run(con, source_id: str, details: dict) -> str:
    run_id = f'run_{uuid.uuid4().hex[:20]}'
    con.execute('''INSERT INTO import_runs(id,source_id,status,details_json)
                   VALUES(?,?,'RUNNING',?)''', (run_id, source_id, js(details)))
    con.commit()
    return run_id


def finish_run(con, run_id: str, status: str, imported: int, skipped: int, errors: int,
               details: dict | None = None) -> None:
    con.execute('''UPDATE import_runs SET status=?, imported_count=?, skipped_count=?,
                   error_count=?, details_json=?, finished_at=datetime('now') WHERE id=?''',
                (status, imported, skipped, errors,
                 js(details or {}), run_id))
    con.commit()


def import_lexicon(con, path: Path) -> dict:
    data = read_lexicon(path)
    run_id = start_run(con, 'curated', {'kind': 'concept_lexicon', 'file': str(path)})
    imported = skipped = errors = 0
    cat_codes = set()
    for index, category in enumerate(data.get('categories', [])):
        code = category['code']
        con.execute('''INSERT INTO concept_categories(code,label_en,label_vi,description,sort_order)
                       VALUES(?,?,?,?,?)
                       ON CONFLICT(code) DO UPDATE SET label_en=excluded.label_en,
                         label_vi=excluded.label_vi, description=excluded.description,
                         sort_order=excluded.sort_order''',
                    (code, category.get('label_en') or code, category.get('label_vi'),
                     category.get('description'), index * 10))
        cat_codes.add(code)

    concept_keys = {c['key'] for c in data['concepts']}
    for concept in data['concepts']:
        key = concept['key']
        category = concept['category']
        if category not in cat_codes:
            print(f'skip {key}: unknown category {category}', file=sys.stderr)
            errors += 1
            continue
        concept_id = f'concept_{key}'
        con.execute('''INSERT INTO concepts(id,key,category,label_en,label_vi,description_en,
                         nsfw_level,actor_min,actor_max,requires_penis,mutex_group,review,updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,'REVIEWED',datetime('now'))
                       ON CONFLICT(key) DO UPDATE SET category=excluded.category,
                         label_en=excluded.label_en, label_vi=excluded.label_vi,
                         description_en=excluded.description_en, nsfw_level=excluded.nsfw_level,
                         actor_min=excluded.actor_min, actor_max=excluded.actor_max,
                         requires_penis=excluded.requires_penis, mutex_group=excluded.mutex_group,
                         review='REVIEWED', updated_at=datetime('now')''',
                    (concept_id, key, category, concept.get('label_en') or key,
                     concept.get('label_vi') or concept.get('labels_vi'),
                     concept.get('description_en') or concept.get('description'),
                     concept.get('nsfw_level') or 'unknown',
                     int(concept.get('actor_min') or 0), concept.get('actor_max'),
                     1 if concept.get('requires_penis') else 0,
                     concept.get('mutex_group')))
        con.execute('DELETE FROM concept_terms WHERE concept_id=?', (concept_id,))
        terms = [(concept.get('label_en') or key, 'CANONICAL')]
        terms += [(t, 'ALIAS') for t in concept.get('terms') or []]
        terms += [(t, 'TRIGGER') for t in concept.get('triggers') or []]
        terms += [(t, 'NEGATIVE') for t in concept.get('negatives') or []]
        seen_terms = set()
        for term, kind in terms:
            normalized = normalize_term(str(term))
            if not normalized or normalized in seen_terms:
                continue
            seen_terms.add(normalized)
            con.execute('''INSERT OR IGNORE INTO concept_terms(concept_id,term,term_kind)
                           VALUES(?,?,?)''', (concept_id, normalized, kind))
        con.execute('DELETE FROM concept_patterns WHERE concept_id=?', (concept_id,))
        for pattern in concept.get('nl_patterns') or []:
            try:
                re.compile(pattern, re.I)
            except re.error as exc:
                print(f'skip pattern {key}: {exc}', file=sys.stderr)
                errors += 1
                continue
            con.execute('''INSERT OR IGNORE INTO concept_patterns(id,concept_id,pattern)
                           VALUES(?,?,?)''',
                        (f'pat_{sha(concept_id + pattern)[:20]}', concept_id, pattern))
        con.execute("DELETE FROM concept_rules WHERE concept_id=? AND review='REVIEWED'",
                    (concept_id,))
        for rule in concept.get('rules') or []:
            target = str(rule.get('target') or '')
            parts = [part.strip() for part in target.split('|') if part.strip()]
            kinds, refs, valid = set(), [], True
            for part in parts:
                if part.startswith('tag:'):
                    kinds.add('TAG')
                    refs.append(part[4:].strip().lower())
                elif part.startswith('concept:'):
                    concept_ref = part[8:].strip()
                    if concept_ref not in concept_keys:
                        valid = False
                        break
                    kinds.add('CONCEPT')
                    refs.append(concept_ref)
                else:
                    valid = False
                    break
            if not valid or len(kinds) != 1 or not refs:
                print(f'skip rule {key}: bad target {target!r}', file=sys.stderr)
                errors += 1
                continue
            target_kind = kinds.pop()
            target_ref = '|'.join(refs)
            relation = rule.get('relation')
            if relation not in {'REQUIRES', 'REQUIRES_ANY', 'CONFLICTS', 'IMPLIES', 'SUGGESTS', 'ENABLES'}:
                errors += 1
                continue
            con.execute('''INSERT OR IGNORE INTO concept_rules(id,concept_id,relation,target_kind,
                             target_ref,severity,note,review)
                           VALUES(?,?,?,?,?,?,?,'REVIEWED')''',
                        (f'rule_{sha(concept_id + relation + target_kind + target_ref)[:20]}',
                         concept_id, relation, target_kind, target_ref,
                         rule.get('severity') or 'WARN', rule.get('note')))
        imported += 1
    con.commit()
    finish_run(con, run_id, 'COMPLETE', imported, skipped, errors,
               {'file': str(path), 'concepts': len(data['concepts'])})
    counts = {
        'concepts': con.execute('SELECT count(*) FROM concepts').fetchone()[0],
        'terms': con.execute('SELECT count(*) FROM concept_terms').fetchone()[0],
        'patterns': con.execute('SELECT count(*) FROM concept_patterns').fetchone()[0],
        'rules': con.execute('SELECT count(*) FROM concept_rules').fetchone()[0],
    }
    return {'status': 'COMPLETE', 'imported': imported, 'errors': errors, **counts}


def iter_image_records(root: Path):
    for path in sorted(root.glob('model-*/version-*/images.jsonl')):
        match = re.search(r'model-(\d+)[\\/]version-(\d+)', str(path))
        model_id = int(match.group(1)) if match else None
        version_id = int(match.group(2)) if match else None
        with path.open('r', encoding='utf-8') as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                yield path, model_id, version_id, record


def import_corpus(con, root: Path, limit: int | None = None) -> dict:
    run_id = start_run(con, SOURCE_ID, {'kind': 'prompt_corpus', 'dir': str(root)})
    imported = skipped = errors = 0
    batch = []
    for path, model_id, version_id, record in iter_image_records(root):
        if limit is not None and imported + len(batch) >= limit:
            break
        meta = record.get('meta') or {}
        prompt = (meta.get('prompt') or '').strip()
        if not prompt:
            skipped += 1
            continue
        external_id = str(record.get('id') or '')
        if not external_id:
            errors += 1
            continue
        params = {key: meta.get(key) for key in PARAM_KEYS if meta.get(key) is not None}
        # prompt/negative đã có cột riêng; giữ toàn bộ meta còn lại, không cắt.
        meta_stored = {key: value for key, value in meta.items()
                       if key not in ('prompt', 'negativePrompt')}
        prompt_sha = sha(prompt)
        corpus_id = f'pc_{sha(SOURCE_ID + ":" + external_id)[:24]}'
        batch.append((corpus_id, SOURCE_ID, external_id, model_id, version_id,
                      record.get('baseModel') or meta.get('baseModel'),
                      record.get('username'),
                      record.get('nsfwLevel'), record.get('width'), record.get('height'),
                      prompt, (meta.get('negativePrompt') or '').strip() or None,
                      js(params), js(meta_stored), prompt_sha))
        if len(batch) >= 500:
            inserted, ignored = _insert_corpus(con, batch)
            imported += inserted
            skipped += ignored
            batch.clear()
    if batch:
        inserted, ignored = _insert_corpus(con, batch)
        imported += inserted
        skipped += ignored
    con.commit()
    finish_run(con, run_id, 'COMPLETE', imported, skipped, errors,
               {'dir': str(root), 'limit': limit})
    total = con.execute('SELECT count(*) FROM prompt_corpus').fetchone()[0]
    return {'status': 'COMPLETE', 'imported': imported, 'skipped': skipped,
            'errors': errors, 'corpus_total': total}


def _insert_corpus(con, rows) -> tuple[int, int]:
    before = con.total_changes
    con.executemany('''INSERT OR IGNORE INTO prompt_corpus(id,source_id,external_id,model_id,
        model_version_id,base_model,author,nsfw_level,width,height,prompt,negative_prompt,
        params_json,meta_json,prompt_sha256,retrieved_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,datetime('now'))''', rows)
    inserted = con.total_changes - before
    return inserted, len(rows) - inserted


MODIFIER_WORDS = {
    'black', 'white', 'red', 'blue', 'green', 'purple', 'pink', 'brown', 'grey', 'gray',
    'yellow', 'orange', 'gold', 'golden', 'silver', 'dark', 'light', 'pale', 'bright',
    'deep', 'low-rise', 'high-waisted', 'off-shoulder', 'strapless', 'sleeveless', 'open',
    'cropped', 'short', 'long', 'big', 'huge', 'small', 'medium', 'thin', 'thick', 'tight',
    'loose', 'oversized', 'shiny', 'glossy', 'wet', 'sheer', 'transparent', 'spiked',
    'highleg', 'micro', 'veiny', 'visible', 'single', 'double', 'low', 'high', 'mini',
    'exposed', 'showing', 'revealing', 'partially', 'fully', 'round', 'wide', 'slim',
    'action', 'very', 'soft', 'colorful', 'tanned',
}
SUFFIX_BLOCK = {'glasses', 'dress', 'crown'}


PATTERN_STOPWORDS = {
    'with', 'from', 'into', 'that', 'this', 'their', 'while', 'when', 'have', 'been',
    'will', 'your', 'more', 'than', 'then', 'them', 'they', 'very', 'over', 'under',
    'after', 'before', 'about', 'other', 'some', 'only', 'also', 'just', 'like',
    'make', 'makes', 'with', 'onto', 'upon', 'around', 'between', 'through',
}


def _pattern_anchors(pattern: str) -> set:
    """Literal words usable as a cheap prefilter for a regex pattern.

    Escapes are stripped first: otherwise ``\\bfoo`` yields the anchor
    ``bfoo`` and the pattern is silently skipped.  Stems such as
    ``trembl(?:es|ing)`` are kept; ``match_prompt`` also probes token
    prefixes, so ``trembling`` still hits.
    """
    cleaned = re.sub(r'\\.', ' ', pattern.lower())
    return {token for token in re.findall(r'[a-z]{4,}', cleaned)
            if len(token) >= 5 and token not in PATTERN_STOPWORDS}


def build_matcher(con):
    exact = defaultdict(list)
    first_word = defaultdict(list)
    concepts = {}
    for row in con.execute('''SELECT ct.term, ct.term_kind, c.id, c.key, c.category, c.review,
                                      c.mutex_group
                              FROM concept_terms ct JOIN concepts c ON c.id=ct.concept_id'''):
        term, kind, concept_id, key, category, review, mutex_group = row
        if kind == 'NEGATIVE':
            continue
        exact[term].append((concept_id, key, kind))
        first_word[term.split()[0]].append((term, concept_id, key, kind))
        concepts[concept_id] = {'key': key, 'category': category, 'review': review,
                                'mutex_group': mutex_group}
    patterns = []
    pattern_map = {}
    branches = []
    for row in con.execute('''SELECT cp.concept_id, cp.pattern, cp.regex_flags, c.key
                              FROM concept_patterns cp JOIN concepts c ON c.id=cp.concept_id'''):
        flags = re.I if 'i' in (row[2] or '') else 0
        try:
            compiled = re.compile(row[1], flags)
        except re.error:
            continue
        patterns.append((row[0], row[3], compiled))
        name = f'p{len(pattern_map)}'
        branches.append(f'(?P<{name}>{row[1]})')
        pattern_map[name] = (row[0], row[3])
    combined = None
    if branches:
        try:
            combined = re.compile('|'.join(branches), re.I)
        except re.error:
            combined = None
            pattern_map = {}
    pattern_index = defaultdict(list)
    pattern_always = []
    for concept_id, key, regex in patterns:
        anchors = _pattern_anchors(regex.pattern)
        if not anchors:
            pattern_always.append((concept_id, key, regex))
        else:
            for token in anchors:
                pattern_index[token].append((concept_id, key, regex))
    # Từ điển term đã có của từng concept (để không sinh rule tự thân).
    own_terms = defaultdict(set)
    for term, kind, concept_id in con.execute('SELECT term, term_kind, concept_id FROM concept_terms'):
        own_terms[concept_id].add(term)
    aliases = {}
    implies = defaultdict(set)
    for antecedent, consequent in con.execute('''SELECT antecedent, consequent
            FROM catalog_tag_relations
            WHERE namespace='danbooru' AND relation_type='ALIAS' AND status='active' '''):
        aliases[normalize_term(antecedent)] = normalize_term(consequent)
    for antecedent, consequent in con.execute('''SELECT antecedent, consequent
            FROM catalog_tag_relations
            WHERE namespace='danbooru' AND relation_type='IMPLIES' AND status='active' '''):
        implies[normalize_term(antecedent)].add(normalize_term(consequent))
    word_index = defaultdict(list)
    suffix_index = defaultdict(list)
    for term, entries in exact.items():
        if ' ' in term:
            continue
        if len(term) >= 4:
            for concept_id, key, kind in entries:
                word_index[term].append((concept_id, key, kind))
        if len(term) >= 5:
            for concept_id, key, kind in entries:
                suffix_index[term[-4:]].append((term, concept_id, key, kind))
    return (exact, first_word, patterns, combined, pattern_map, concepts, own_terms,
            aliases, implies, word_index, suffix_index, pattern_index, pattern_always)


APPEARANCE_RE = re.compile(
    r'\b(?:hair|eyes?|eyebrows?|eyelash(?:es)?|ears?|tails?|horns?|wings?|halo|claws?|'
    r'freckles?|moles?|scars?|tattoo|makeup|lipstick|nails?|teeth)\b', re.I)


def _is_appearance_tag(tag: str) -> bool:
    return bool(APPEARANCE_RE.search(tag))


def _is_noise_tag(tag: str) -> bool:
    return (is_meta_tag(tag) or _is_appearance_tag(tag) or bool(CLOTHING_RE.search(tag))
            or tag in NOISE_TAGS or bool(re.search(r'\d', tag)))


def _singular(word: str) -> str:
    if len(word) > 3 and word.endswith('s') and not word.endswith('ss'):
        return word[:-1]
    return word


def _term_covers(terms, target: str) -> bool:
    words = [_singular(word) for word in target.split()]
    if not words:
        return False
    for term in terms:
        term_words = [_singular(word) for word in term.split()]
        if all(word in term_words for word in words):
            return True
    return False


def _load_implies(con):
    implies = defaultdict(set)
    for antecedent, consequent in con.execute('''SELECT antecedent, consequent
            FROM catalog_tag_relations
            WHERE namespace='danbooru' AND relation_type='IMPLIES' AND status='active' '''):
        implies[normalize_term(antecedent)].add(normalize_term(consequent))
    return implies


def _tag_present(tags, target: str, implies=None) -> bool:
    if target in tags:
        return True
    words = target.split()
    if not words:
        return False
    for tag in tags:
        tag_words = tag.split()
        if all(word in tag_words for word in words):
            return True
    if implies:
        seen = set()
        stack = list(tags)
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(implies.get(current, ()))
        for tag in seen:
            tag_words = tag.split()
            if all(word in tag_words for word in words):
                return True
    return False


def _collect_nl_phrase(text: str, counter: Counter, example: dict, corpus_id: str) -> None:
    words = re.findall(r"[A-Za-z']+", text or '')
    low = [word.lower() for word in words]
    for index, word in enumerate(low):
        if not VERB_RE.fullmatch(word):
            continue
        best = None
        for span in (low[index:index + 3], low[index:index + 4],
                     low[max(0, index - 1):index + 3]):
            if 2 <= len(span) <= 4 and BODY_RE.search(' '.join(span)):
                best = span
                break
        if best:
            phrase = ' '.join(best)
            counter[phrase] += 1
            example.setdefault(phrase, corpus_id)


def _nl_phrases(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z']+", text or '')
    low = [word.lower() for word in words]
    phrases = []
    for index, word in enumerate(low):
        if not VERB_RE.fullmatch(word):
            continue
        for span in (low[index:index + 3], low[index:index + 4],
                     low[max(0, index - 1):index + 3]):
            if 2 <= len(span) <= 4 and BODY_RE.search(' '.join(span)):
                phrases.append(' '.join(span))
                break
    return phrases


def match_prompt(parsed, exact, first_word, patterns, combined, pattern_map, aliases,
                 word_index=None, suffix_index=None, pattern_index=None,
                 pattern_always=None):
    found = {}
    for tag in parsed['tags']:
        term = tag['term']
        hits = exact.get(term, ())
        kind_override = None
        canonical = None
        if not hits:
            probe = term
            for _ in range(3):
                nxt = aliases.get(probe)
                if not nxt or nxt == probe:
                    break
                probe = nxt
                hits = exact.get(probe, ())
                if hits:
                    kind_override = 'ALIAS'
                    canonical = probe
                    break
        if not hits:
            for word in set(term.split()):
                if word in TAG_PREFIX_TERMS and exact.get(word):
                    hits = exact[word]
                    kind_override = 'PREFIX'
                    break
        if not hits:
            padded = f' {term} '
            for word in set(term.split()):
                for candidate, concept_id, key, kind in first_word.get(word, ()):
                    if ' ' not in candidate:
                        continue
                    if f' {candidate} ' in padded:
                        hits = [(concept_id, key, kind)]
                        kind_override = 'PHRASE'
                        break
                if hits:
                    break
        if not hits:
            words = term.split()
            for index in range(1, min(3, len(words))):
                if words[index - 1] not in MODIFIER_WORDS:
                    break
                remainder = ' '.join(words[index:])
                if exact.get(remainder):
                    hits = list(exact[remainder])
                    kind_override = 'MODIFIER'
                    break
                probe = remainder
                for _ in range(2):
                    nxt = aliases.get(probe)
                    if not nxt or nxt == probe:
                        break
                    probe = nxt
                    if exact.get(probe):
                        hits = list(exact[probe])
                        kind_override = 'MODIFIER'
                        break
                if hits:
                    break
        if not hits and word_index:
            collected = []
            words = term.split()
            if len(words) == 1:
                collected.extend(word_index.get(term, ()))
            else:
                for word in set(words):
                    others = [other for other in words if other != word]
                    if all(other in MODIFIER_WORDS or other in {'and', 'with', 'of'}
                           for other in others):
                        collected.extend(word_index.get(word, ()))
            if collected:
                hits = collected
                kind_override = 'CONTAIN'
        if not hits and suffix_index:
            for candidate, concept_id, key, kind in suffix_index.get(term[-4:], ()):
                if candidate in SUFFIX_BLOCK:
                    continue
                if term != candidate and term.endswith(candidate):
                    hits = [(concept_id, key, kind)]
                    kind_override = 'SUFFIX'
                    break
        for concept_id, key, kind in hits:
            if concept_id not in found:
                found[concept_id] = {'key': key, 'term': term,
                                     'kind': kind_override or kind,
                                     'source': 'tag', 'position': tag['position'],
                                     'weight': tag['weight'],
                                     'canonical': canonical}
    for sentence in parsed['sentences']:
        text = ' ' + normalize_term(sentence['text']) + ' '
        tokens = set(re.findall(r'[a-z0-9]+', text))
        for token in tokens:
            for term, concept_id, key, kind in first_word.get(token, ()):
                if concept_id in found:
                    continue
                if f' {term} ' in text:
                    found[concept_id] = {'key': key, 'term': term, 'kind': kind,
                                         'source': 'natural', 'position': sentence['position'],
                                         'weight': 1.0}
        if pattern_index is not None:
            text = sentence['text'].lower()
            tokens = set(re.findall(r'[a-z]{4,}', text))
            probes = set(tokens)
            for token in tokens:
                for end in range(5, len(token)):
                    probes.add(token[:end])
            candidates = {}
            for probe in probes:
                for concept_id, key, regex in pattern_index.get(probe, ()):
                    candidates.setdefault(concept_id, (concept_id, key, regex))
            for concept_id, key, regex in (pattern_always or ()):
                candidates.setdefault(concept_id, (concept_id, key, regex))
            for concept_id, key, regex in candidates.values():
                if concept_id in found:
                    continue
                match = regex.search(sentence['text'])
                if match:
                    found[concept_id] = {'key': key, 'term': match.group(0), 'kind': 'PATTERN',
                                         'source': 'pattern',
                                         'position': sentence['position'], 'weight': 1.0}
        elif combined is not None:
            for match in combined.finditer(sentence['text']):
                name = match.lastgroup
                if not name or name not in pattern_map:
                    continue
                concept_id, key = pattern_map[name]
                if concept_id in found:
                    continue
                found[concept_id] = {'key': key, 'term': match.group(0), 'kind': 'PATTERN',
                                     'source': 'pattern', 'position': sentence['position'],
                                     'weight': 1.0}
        else:
            for concept_id, key, regex in patterns:
                if concept_id in found:
                    continue
                if regex.search(sentence['text']):
                    found[concept_id] = {'key': key, 'term': regex.pattern, 'kind': 'PATTERN',
                                         'source': 'pattern',
                                         'position': sentence['position'], 'weight': 1.0}
    return found


def _process_prompt(corpus_id: str, prompt_sha: str, prompt: str, matcher) -> tuple:
    (exact, first_word, patterns, combined, pattern_map, concepts, own_terms,
     aliases, implies, word_index, suffix_index, pattern_index,
     pattern_always) = matcher
    parsed = parse_prompt(prompt)
    matches = match_prompt(parsed, exact, first_word, patterns, combined,
                           pattern_map, aliases, word_index, suffix_index,
                           pattern_index, pattern_always)
    subjects = subject_counts(parsed['tag_terms'])
    evidence = []
    for concept_id, hit in matches.items():
        context = dict(subjects)
        if hit.get('canonical'):
            context['canonical'] = hit['canonical']
        evidence.append((
            f'ev_{sha(concept_id + corpus_id + hit["term"] + hit["source"])[:24]}',
            concept_id, corpus_id, hit['term'], hit['kind'], hit['source'],
            hit['position'], hit['weight'], js(context)))
    phrases = []
    for sentence in parsed['sentences']:
        phrases.extend(_nl_phrases(sentence['text']))
    summary = {
        'sha': prompt_sha,
        'corpus_id': corpus_id,
        'concepts': list(matches.keys()),
        'tags': list(set(parsed['tag_terms'])),
        'subjects': subjects,
        'phrases': phrases,
    }
    return evidence, summary


_WORKER_MATCHER = None
_WORKER_CON = None


def _init_worker(db_path: str) -> None:
    global _WORKER_MATCHER, _WORKER_CON
    _WORKER_CON = sqlite3.connect(db_path)
    _WORKER_MATCHER = build_matcher(_WORKER_CON)


def _process_chunk(ids: list[str]) -> tuple:
    if not ids:
        return [], []
    placeholders = ','.join('?' for _ in ids)
    rows = _WORKER_CON.execute(
        f'SELECT id, prompt_sha256, prompt FROM prompt_corpus WHERE id IN ({placeholders})',
        ids).fetchall()
    evidence, summaries = [], []
    for corpus_id, prompt_sha, prompt in rows:
        ev, summary = _process_prompt(corpus_id, prompt_sha, prompt, _WORKER_MATCHER)
        evidence.extend(ev)
        summaries.append(summary)
    return evidence, summaries


def _merge_summary(summary, shas, sha_tags, sha_subjects, tag_support,
                   nl_phrases, nl_example) -> None:
    sha_value = summary['sha']
    shas.setdefault(sha_value, set()).update(summary['concepts'])
    sha_tags.setdefault(sha_value, set()).update(summary['tags'])
    sha_subjects.setdefault(sha_value, summary['subjects'])
    tag_support.update(summary['tags'])
    if summary['phrases']:
        nl_phrases.update(summary['phrases'])
        for phrase in summary['phrases']:
            nl_example.setdefault(phrase, summary['corpus_id'])


def derive(con, min_support: int = 5, max_prompts: int | None = None,
           workers: int = 1) -> dict:
    con.execute('PRAGMA synchronous=NORMAL')
    con.execute('PRAGMA cache_size=-200000')
    con.execute('PRAGMA temp_store=MEMORY')
    t_start = time.time()
    stamp = now_iso()
    run_id = start_run(con, SOURCE_ID, {'kind': 'derive', 'min_support': min_support})
    (exact, first_word, patterns, combined, pattern_map, concepts, own_terms,
     aliases, implies, word_index, suffix_index, pattern_index,
     pattern_always) = build_matcher(con)
    con.execute('DELETE FROM concept_rule_stats')
    con.execute("DELETE FROM concept_rules WHERE review='SUGGESTED'")
    con.execute('DROP TABLE IF EXISTS concept_evidence_stage')
    con.execute(f'''CREATE TABLE concept_evidence_stage (
        id TEXT NOT NULL,
        concept_id TEXT NOT NULL,
        corpus_id TEXT NOT NULL,
        matched_term TEXT NOT NULL,
        term_kind TEXT NOT NULL,
        source TEXT NOT NULL,
        position INTEGER,
        weight REAL,
        context_json TEXT NOT NULL DEFAULT '{{}}',
        created_at TEXT NOT NULL DEFAULT '${stamp}'
    )''')
    con.execute('DELETE FROM concept_cooccurrence')
    con.execute('DELETE FROM concept_candidates')
    con.commit()
    con.execute('PRAGMA synchronous=OFF')
    character_tags = {row[0] for row in con.execute(
        "SELECT name FROM catalog_tags WHERE namespace='danbooru' AND category IN (1,3,4)")}
    nl_phrases = Counter()
    nl_example = {}
    shas = {}
    sha_tags = {}
    sha_subjects = {}
    tag_support = Counter()
    evidence_rows = []
    processed = 0
    def flush_evidence():
        if evidence_rows:
            con.executemany('''INSERT INTO concept_evidence_stage(id,concept_id,corpus_id,
                matched_term,term_kind,source,position,weight,context_json)
                VALUES(?,?,?,?,?,?,?,?,?)''', evidence_rows)
            evidence_rows.clear()
            con.commit()

    if workers > 1:
        ids = [row[0] for row in con.execute('SELECT id FROM prompt_corpus ORDER BY id')]
        if max_prompts is not None:
            ids = ids[:max_prompts]
        chunks = [ids[i:i + 700] for i in range(0, len(ids), 700)]
        db_path = con.execute('PRAGMA database_list').fetchone()[2]
        print(f'  parallel match: {workers} workers, {len(chunks)} chunks', flush=True)
        with concurrent.futures.ProcessPoolExecutor(
                max_workers=workers, initializer=_init_worker,
                initargs=(db_path,)) as executor:
            futures = [executor.submit(_process_chunk, chunk) for chunk in chunks]
            for future in concurrent.futures.as_completed(futures):
                evidence, summaries = future.result()
                evidence_rows.extend(evidence)
                for summary in summaries:
                    _merge_summary(summary, shas, sha_tags, sha_subjects, tag_support,
                                   nl_phrases, nl_example)
                processed += len(summaries)
                if len(evidence_rows) >= 20000:
                    flush_evidence()
                if processed % 20000 == 0:
                    print(f'  derived {processed} prompts...', flush=True)
    else:
        for corpus_id, prompt_sha, prompt in con.execute(
                'SELECT id, prompt_sha256, prompt FROM prompt_corpus ORDER BY id'):
            if max_prompts is not None and processed >= max_prompts:
                break
            evidence, summary = _process_prompt(corpus_id, prompt_sha, prompt,
                                                (exact, first_word, patterns, combined,
                                                 pattern_map, concepts, own_terms, aliases,
                                                 implies, word_index, suffix_index,
                                                 pattern_index, pattern_always))
            evidence_rows.extend(evidence)
            _merge_summary(summary, shas, sha_tags, sha_subjects, tag_support,
                           nl_phrases, nl_example)
            processed += 1
            if len(evidence_rows) >= 5000:
                flush_evidence()
            if processed % 10000 == 0:
                print(f'  derived {processed} prompts...', flush=True)
    flush_evidence()
    con.execute('DROP VIEW IF EXISTS v_concept_support')
    con.execute('DROP VIEW IF EXISTS v_concept_author_support')
    con.execute('DROP TABLE IF EXISTS concept_evidence')
    con.execute('''CREATE TABLE concept_evidence (
        concept_id TEXT NOT NULL,
        corpus_id TEXT NOT NULL,
        matched_term TEXT NOT NULL,
        term_kind TEXT NOT NULL,
        source TEXT NOT NULL,
        position INTEGER,
        weight REAL,
        PRIMARY KEY (concept_id, corpus_id, matched_term, source)
    ) WITHOUT ROWID''')
    con.execute('''INSERT OR IGNORE INTO concept_evidence
        (concept_id, corpus_id, matched_term, term_kind, source, position, weight)
        SELECT concept_id, corpus_id, matched_term, term_kind, source, position, weight
        FROM concept_evidence_stage''')
    con.execute('DROP TABLE concept_evidence_stage')
    con.execute('CREATE INDEX idx_concept_evidence_corpus ON concept_evidence(corpus_id)')
    ensure_support_views(con)
    con.commit()
    con.execute('PRAGMA synchronous=NORMAL')
    print(f'  phase match: {time.time() - t_start:.1f}s', flush=True)

    sha_list = list(shas.keys())
    total = len(sha_list)
    concept_support = Counter()
    for sha_value, concept_ids in shas.items():
        for concept_id in concept_ids:
            concept_support[concept_id] += 1
    pairs = Counter()
    eligible = {cid for cid, count in concept_support.items() if count >= min_support}
    for concept_ids in shas.values():
        relevant = sorted(concept_ids & eligible)
        for a, b in itertools.combinations(relevant, 2):
            pairs[(a, b)] += 1

    pair_rows = []
    for (a, b), both in pairs.items():
        a_count = concept_support[a]
        b_count = concept_support[b]
        lift = (both / total) / ((a_count / total) * (b_count / total)) if total else 0.0
        pair_rows.append((a, b, both, a_count, b_count, round(lift, 4), now_iso()))
    con.executemany('''INSERT OR REPLACE INTO concept_cooccurrence(concept_a,concept_b,both_count,
        a_count,b_count,lift,updated_at) VALUES(?,?,?,?,?,?,?)''', pair_rows)
    con.commit()
    print(f'  phase pairs: {time.time() - t_start:.1f}s', flush=True)

    total_prompts = total or 1
    top_tags = [tag for tag, count in tag_support.most_common(500)
                if count >= min_support and not _is_noise_tag(tag)
                and not SUBJECT_TAG_RE.match(tag)]
    top_tag_set = set(top_tags)
    tag_df = {tag: count / total_prompts for tag, count in tag_support.items()}
    tag_by_concept = defaultdict(Counter)
    for sha_value, concept_ids in shas.items():
        tags = sha_tags.get(sha_value, set()) & top_tag_set
        for concept_id in concept_ids & eligible:
            for tag in tags:
                tag_by_concept[concept_id][tag] += 1

    suggested = 0
    for concept_id, counter in tag_by_concept.items():
        support = concept_support[concept_id]
        if support < max(min_support, 10):
            continue
        ranked = []
        for tag, count in counter.items():
            ratio = count / support
            df = tag_df.get(tag, 0)
            if ratio < 0.9 or df <= 0 or df > 0.25 or count < max(min_support, 8):
                continue
            if tag in own_terms[concept_id] or _is_noise_tag(tag):
                continue
            if '(' in tag or ')' in tag:
                continue
            lift = ratio / df
            if lift < 4.0:
                continue
            ranked.append((tag, ratio, lift))
        for tag, ratio, lift in sorted(ranked, key=lambda row: -row[2])[:3]:
            rule_id = f'rule_{sha(concept_id + "REQUIRES|TAG|" + tag)[:20]}'
            before = con.total_changes
            con.execute('''INSERT OR IGNORE INTO concept_rules(id,concept_id,relation,target_kind,
                target_ref,severity,note,review) VALUES(?,?,'REQUIRES','TAG',?,'WARN',?,'SUGGESTED')''',
                (rule_id, concept_id, tag,
                 f'observed in {ratio:.0%} of prompts; lift={lift:.2f}'))
            suggested += con.total_changes - before
    min_pair = max(min_support, 5)
    suggests_left = 300
    conflicts_left = 100
    for (a, b), both in sorted(pairs.items(), key=lambda kv: -kv[1])[:6000]:
        if both < min_pair:
            continue
        a_count = concept_support[a]
        b_count = concept_support[b]
        lift = (both / total) / ((a_count / total) * (b_count / total)) if total else 0.0
        relation = None
        same_mutex = (concepts[a].get('mutex_group')
                      and concepts[a].get('mutex_group') == concepts[b].get('mutex_group'))
        if lift <= 0.15 and conflicts_left > 0 and same_mutex:
            relation, conflicts_left = 'CONFLICTS', conflicts_left - 1
        elif lift >= 4.0 and suggests_left > 0:
            relation, suggests_left = 'SUGGESTS', suggests_left - 1
        if not relation:
            continue
        rule_id = f'rule_{sha(a + relation + "CONCEPT|" + b)[:20]}'
        before = con.total_changes
        con.execute('''INSERT OR IGNORE INTO concept_rules(id,concept_id,relation,target_kind,
            target_ref,severity,note,review) VALUES(?,?,?,'CONCEPT',?,?,?,'SUGGESTED')''',
            (rule_id, a, relation, concepts.get(b, {}).get('key', b),
             'ERROR' if relation == 'CONFLICTS' else 'INFO',
             f'lift={lift:.2f}, both={both}'))
        suggested += con.total_changes - before

    # CONFLICTS: chỉ trong cùng mutex_group (tư thế, khung hình, góc máy, độ che phủ...).
    mutex = defaultdict(list)
    for concept_id, info in concepts.items():
        if info.get('mutex_group'):
            mutex[info['mutex_group']].append(concept_id)
    zero_pairs = []
    for group, members in mutex.items():
        for a, b in itertools.combinations(sorted(members), 2):
            if pairs.get((a, b)):
                continue
            if concept_support[a] < max(min_support, 10) or concept_support[b] < max(min_support, 10):
                continue
            zero_pairs.append((a, b, min(concept_support[a], concept_support[b]), group))
    for a, b, _, group in sorted(zero_pairs, key=lambda row: -row[2])[:60]:
        rule_id = f'rule_{sha(a + "CONFLICTS|CONCEPT|" + b)[:20]}'
        before = con.total_changes
        con.execute('''INSERT OR IGNORE INTO concept_rules(id,concept_id,relation,target_kind,
            target_ref,severity,note,review) VALUES(?,?,'CONFLICTS','CONCEPT',?,'ERROR',?,'SUGGESTED')''',
            (rule_id, a, concepts.get(b, {}).get('key', b),
             f'mutex {group}: never co-occurs; support={concept_support[a]} vs {concept_support[b]}'))
        suggested += con.total_changes - before

    # CONFLICTS: tag gần như không bao giờ đi với concept dù phổ biến toàn corpus.
    for concept_id, counter in tag_by_concept.items():
        support = concept_support[concept_id]
        if support < max(min_support, 10):
            continue
        blocked = []
        for tag in top_tags:
            if tag not in CONFLICT_TAGS or tag in own_terms[concept_id]:
                continue
            ratio = counter.get(tag, 0) / support
            df = tag_df.get(tag, 0)
            if ratio <= 0.02 and df >= 0.2:
                blocked.append((tag, df))
        for tag, df in sorted(blocked, key=lambda row: -row[1])[:1]:
            rule_id = f'rule_{sha(concept_id + "CONFLICTS|TAG|" + tag)[:20]}'
            before = con.total_changes
            con.execute('''INSERT OR IGNORE INTO concept_rules(id,concept_id,relation,target_kind,
                target_ref,severity,note,review) VALUES(?,?,'CONFLICTS','TAG',?,'ERROR',?,'SUGGESTED')''',
                (rule_id, concept_id, tag, f'observed in {ratio:.0%} despite tag df={df:.0%}'))
            suggested += con.total_changes - before
    con.commit()

    print(f'  phase rules: {time.time() - t_start:.1f}s', flush=True)
    _insert_candidates(con, shas, sha_tags, exact, tag_support, min_support,
                       character_tags, nl_phrases, nl_example)
    print(f'  phase candidates: {time.time() - t_start:.1f}s', flush=True)
    _update_rule_stats(con, shas, sha_tags, processed, implies, own_terms)
    print(f'  phase stats: {time.time() - t_start:.1f}s', flush=True)
    finish_run(con, run_id, 'COMPLETE', processed, 0, 0,
               {'min_support': min_support, 'prompts': processed, 'pairs': len(pair_rows),
                'suggested_rules': suggested})
    return {'status': 'COMPLETE', 'prompts': processed, 'unique_prompts': total,
            'concepts_matched': len(concept_support), 'pairs': len(pair_rows),
            'suggested_rules': suggested}


def _insert_candidates(con, shas, sha_tags, exact, tag_support, min_support,
                       character_tags, nl_phrases, nl_example):
    counter = Counter()
    example = {}
    for sha_value, tags in sha_tags.items():
        for tag in tags:
            if tag in exact or _is_noise_tag(tag) or tag in character_tags:
                continue
            if not CANDIDATE_HINT_RE.search(tag):
                continue
            if SUBJECT_TAG_RE.match(tag) or '(' in tag or ')' in tag or '@' in tag:
                continue
            if len(tag) > 40 or len(tag) < 3:
                continue
            counter[tag] += 1
            example.setdefault(tag, sha_value)
    for term, count in counter.items():
        if count < min_support:
            continue
        con.execute('''INSERT INTO concept_candidates(id,term,normalized_term,source_kind,
            category_guess,support_count,example_corpus_id,status)
            VALUES(?,?,?,? ,NULL,?,?,'SUGGESTED')
            ON CONFLICT(normalized_term,source_kind) DO UPDATE SET
              support_count=excluded.support_count, updated_at=datetime('now')''',
            (f'cand_{sha("TAG|" + term)[:20]}', term, term, 'TAG', count,
             _corpus_for_sha(con, example.get(term))))
    for phrase, count in nl_phrases.items():
        if count < max(min_support, 3) or not CANDIDATE_HINT_RE.search(phrase):
            continue
        con.execute('''INSERT INTO concept_candidates(id,term,normalized_term,source_kind,
            category_guess,support_count,example_corpus_id,status)
            VALUES(?,?,?,'NL_PHRASE',NULL,?,?,'SUGGESTED')
            ON CONFLICT(normalized_term,source_kind) DO UPDATE SET
              support_count=excluded.support_count, updated_at=datetime('now')''',
            (f'cand_{sha("NL_PHRASE|" + phrase)[:20]}', phrase, phrase, count,
             _corpus_for_sha(con, nl_example.get(phrase))))
    con.commit()


def _corpus_for_sha(con, prompt_sha):
    if not prompt_sha:
        return None
    row = con.execute('SELECT id FROM prompt_corpus WHERE prompt_sha256=? LIMIT 1',
                      (prompt_sha,)).fetchone()
    return row[0] if row else None


def _update_rule_stats(con, shas, sha_tags, processed, implies=None, own_terms=None):
    """Tính rule stats trong một lượt theo prompt thay vì lặp rule x support."""
    con.execute('DELETE FROM concept_rule_stats')
    rules = list(con.execute('''SELECT id,concept_id,relation,target_kind,target_ref
                                FROM concept_rules'''))
    key_to_id = {row[1]: row[0] for row in con.execute('SELECT id,key FROM concepts')}
    rules_by_concept = defaultdict(list)
    stats = {rule_id: [0, 0, 0] for rule_id, *_ in rules}
    for rule_id, concept_id, relation, target_kind, target_ref in rules:
        targets = tuple(t.strip() for t in target_ref.split('|') if t.strip())
        if targets:
            rules_by_concept[concept_id].append((rule_id, relation, target_kind, targets))
    for sha_value, concept_ids in shas.items():
        tags = sha_tags.get(sha_value, set())
        if implies:
            closure = set(tags)
            frontier = list(tags)
            for _ in range(2):
                nxt = []
                for tag in frontier:
                    for implied in implies.get(tag, ()):
                        if implied not in closure:
                            closure.add(implied)
                            nxt.append(implied)
                frontier = nxt
                if not frontier:
                    break
        else:
            closure = tags
        multi_cache = {}
        for concept_id in concept_ids:
            for rule_id, relation, target_kind, targets in rules_by_concept.get(concept_id, ()):
                if target_kind == 'CONCEPT':
                    hits = [key_to_id.get(t, t) in concept_ids for t in targets]
                elif own_terms and all(_term_covers(own_terms.get(concept_id, ()), t)
                                       for t in targets):
                    hits = [True for _ in targets]
                else:
                    hits = []
                    for target in targets:
                        if ' ' in target:
                            if target not in multi_cache:
                                words = target.split()
                                multi_cache[target] = any(
                                    all(word in tag.split() for word in words)
                                    for tag in closure)
                            hits.append(multi_cache[target])
                        else:
                            hits.append(target in closure)
                hit = any(hits) if relation == 'REQUIRES_ANY' else all(hits)
                row = stats[rule_id]
                row[0] += 1
                if relation == 'CONFLICTS':
                    if hit:
                        row[2] += 1
                    else:
                        row[1] += 1
                elif relation in ('REQUIRES', 'REQUIRES_ANY', 'IMPLIES', 'ENABLES'):
                    if hit:
                        row[1] += 1
                    else:
                        row[2] += 1
                elif hit:
                    row[1] += 1
    rows = [(rule_id, values[0], values[1], values[2]) for rule_id, values in stats.items()]
    con.executemany('''INSERT OR REPLACE INTO concept_rule_stats(rule_id,checked_count,
        satisfied_count,violated_count,updated_at)
        VALUES(?,?,?,?,datetime('now'))''', rows)
    con.commit()


def ensure_support_views(con) -> None:
    con.execute('''CREATE VIEW IF NOT EXISTS v_concept_support AS
        SELECT e.concept_id, c.key, c.category, c.review,
               count(DISTINCT p.prompt_sha256) AS prompt_support,
               sum(CASE WHEN e.source = 'natural' THEN 1 ELSE 0 END) AS natural_hits,
               sum(CASE WHEN e.source = 'pattern' THEN 1 ELSE 0 END) AS pattern_hits
        FROM concept_evidence e
        JOIN concepts c ON c.id = e.concept_id
        JOIN prompt_corpus p ON p.id = e.corpus_id
        GROUP BY e.concept_id''')
    con.execute('''CREATE VIEW IF NOT EXISTS v_concept_author_support AS
        SELECT e.concept_id, p.author, count(DISTINCT p.prompt_sha256) AS prompt_support
        FROM concept_evidence e
        JOIN prompt_corpus p ON p.id = e.corpus_id
        WHERE p.author IS NOT NULL AND p.author <> ''
        GROUP BY e.concept_id, p.author''')


def _refresh_mutex_conflicts(con) -> int:
    support = {row[0]: row[1] for row in con.execute(
        'SELECT concept_id, count(DISTINCT corpus_id) FROM concept_evidence GROUP BY 1')}
    groups = defaultdict(list)
    for concept_id, key, mutex_group in con.execute(
            'SELECT id,key,mutex_group FROM concepts WHERE mutex_group IS NOT NULL'):
        groups[mutex_group].append((concept_id, key))
    existing = {(row[0], row[1]) for row in con.execute(
        'SELECT concept_a,concept_b FROM concept_cooccurrence')}
    added = 0
    for mutex_group, members in groups.items():
        for (a, key_a), (b, key_b) in itertools.combinations(sorted(members), 2):
            if (a, b) in existing or (b, a) in existing:
                continue
            if support.get(a, 0) < 10 or support.get(b, 0) < 10:
                continue
            rule_id = f'rule_{sha(a + "CONFLICTS|CONCEPT|" + b)[:20]}'
            before = con.total_changes
            con.execute('''INSERT OR IGNORE INTO concept_rules(id,concept_id,relation,target_kind,
                target_ref,severity,note,review)
                VALUES(?,?,'CONFLICTS','CONCEPT',?,'ERROR',?,'SUGGESTED')''',
                (rule_id, a, key_b, f'mutex {mutex_group}; never co-occurs'))
            added += con.total_changes - before
    con.commit()
    return added


def refresh_stats(con) -> dict:
    implies = _load_implies(con)
    own_terms = defaultdict(set)
    for term, concept_id in con.execute('SELECT term, concept_id FROM concept_terms'):
        own_terms[concept_id].add(term)
    sha_concepts = defaultdict(set)
    for prompt_sha, concept_id in con.execute('''SELECT p.prompt_sha256, e.concept_id
            FROM concept_evidence e JOIN prompt_corpus p ON p.id = e.corpus_id'''):
        sha_concepts[prompt_sha].add(concept_id)
    sha_tags = {}
    processed = 0
    for prompt_sha, prompt in con.execute('SELECT prompt_sha256, prompt FROM prompt_corpus'):
        sha_tags[prompt_sha] = set(parse_prompt(prompt)['tag_terms'])
        processed += 1
    con.execute("DELETE FROM concept_rules WHERE review='SUGGESTED' AND relation='CONFLICTS'")
    con.commit()
    mutex_added = _refresh_mutex_conflicts(con)
    _update_rule_stats(con, sha_concepts, sha_tags, processed, implies, own_terms)
    return {'prompts': processed, 'concepts_with_evidence': len(sha_concepts),
            'mutex_conflicts': mutex_added}


def report(con) -> dict:
    counts = {
        'concepts': con.execute('SELECT count(*) FROM concepts').fetchone()[0],
        'terms': con.execute('SELECT count(*) FROM concept_terms').fetchone()[0],
        'patterns': con.execute('SELECT count(*) FROM concept_patterns').fetchone()[0],
        'rules_reviewed': con.execute("SELECT count(*) FROM concept_rules WHERE review='REVIEWED'").fetchone()[0],
        'rules_suggested': con.execute("SELECT count(*) FROM concept_rules WHERE review='SUGGESTED'").fetchone()[0],
        'corpus': con.execute('SELECT count(*) FROM prompt_corpus').fetchone()[0],
        'corpus_unique': con.execute('SELECT count(DISTINCT prompt_sha256) FROM prompt_corpus').fetchone()[0],
        'evidence': con.execute('SELECT count(*) FROM concept_evidence').fetchone()[0],
        'alias_hits': con.execute("SELECT count(*) FROM concept_evidence WHERE term_kind='ALIAS'").fetchone()[0],
        'natural_hits': con.execute("SELECT count(*) FROM concept_evidence WHERE source='natural'").fetchone()[0],
        'pattern_hits': con.execute("SELECT count(*) FROM concept_evidence WHERE source='pattern'").fetchone()[0],
        'candidates': con.execute('SELECT count(*) FROM concept_candidates').fetchone()[0],
    }
    by_category = con.execute('''SELECT c.category, count(*) FROM concepts c
                                 GROUP BY c.category ORDER BY 2 DESC''').fetchall()
    top_concepts = con.execute('''SELECT key, category, prompt_support FROM v_concept_support
                                  ORDER BY prompt_support DESC LIMIT 25''').fetchall()
    top_candidates = con.execute('''SELECT term, source_kind, support_count FROM concept_candidates
                                    ORDER BY support_count DESC LIMIT 25''').fetchall()
    weak_rules = con.execute('''SELECT c.key, r.relation, r.target_ref,
                                       s.checked_count, s.violated_count
                                FROM concept_rule_stats s
                                JOIN concept_rules r ON r.id=s.rule_id
                                JOIN concepts c ON c.id=r.concept_id
                                WHERE r.relation='REQUIRES' AND s.violated_count > 0
                                ORDER BY s.violated_count DESC LIMIT 20''').fetchall()
    return {
        'counts': counts,
        'by_category': [list(row) for row in by_category],
        'top_concepts': [list(row) for row in top_concepts],
        'top_candidates': [list(row) for row in top_candidates],
        'rules_with_violations': [list(row) for row in weak_rules],
    }


def command_import_lexicon(args) -> int:
    con = connect(Path(args.db))
    apply_migrations(con)
    ensure_sources(con)
    print(json.dumps(import_lexicon(con, Path(args.file)), ensure_ascii=False, indent=2))
    return 0


def command_import_corpus(args) -> int:
    con = connect(Path(args.db))
    apply_migrations(con)
    ensure_sources(con)
    print(json.dumps(import_corpus(con, Path(args.dir), args.limit),
                     ensure_ascii=False, indent=2))
    return 0


def command_derive(args) -> int:
    con = connect(Path(args.db))
    apply_migrations(con)
    ensure_sources(con)
    print(json.dumps(derive(con, args.min_support, args.max_prompts, args.workers),
                     ensure_ascii=False, indent=2))
    return 0


def command_refresh_stats(args) -> int:
    con = connect(Path(args.db))
    apply_migrations(con)
    ensure_sources(con)
    print(json.dumps(refresh_stats(con), ensure_ascii=False, indent=2))
    return 0


def command_report(args) -> int:
    con = connect(Path(args.db))
    apply_migrations(con)
    ensure_sources(con)
    print(json.dumps(report(con), ensure_ascii=False, indent=2))
    return 0


def command_query(args) -> int:
    con = connect(Path(args.db))
    apply_migrations(con)
    clauses, params = [], []
    if args.key:
        clauses.append('c.key = ?')
        params.append(args.key)
    if args.category:
        clauses.append('c.category = ?')
        params.append(args.category.upper())
    if args.text:
        clauses.append('(c.key LIKE ? OR c.label_en LIKE ?)')
        like = f'%{args.text.lower()}%'
        params.extend([like, like])
    sql = '''SELECT c.id, c.key, c.category, c.label_en, c.nsfw_level, c.actor_min,
                    c.actor_max, c.requires_penis, c.mutex_group, c.review,
                    COALESCE(v.prompt_support, 0) AS prompt_support
             FROM concepts c LEFT JOIN v_concept_support v ON v.concept_id = c.id'''
    if clauses:
        sql += ' WHERE ' + ' AND '.join(clauses)
    sql += ' ORDER BY prompt_support DESC, c.key LIMIT ?'
    params.append(args.limit)
    rows = []
    for row in con.execute(sql, params):
        concept_id = row[0]
        terms = [t[0] for t in con.execute(
            'SELECT term FROM concept_terms WHERE concept_id=? ORDER BY term_kind, term',
            (concept_id,))]
        rules = [{'relation': r[0], 'target': ('concept:' if r[1] == 'CONCEPT' else 'tag:') + r[2],
                  'severity': r[3], 'review': r[4], 'note': r[5]}
                 for r in con.execute('''SELECT relation,target_kind,target_ref,severity,review,note
                                         FROM concept_rules WHERE concept_id=?
                                         ORDER BY relation, target_ref''', (concept_id,))]
        rows.append({'key': row[1], 'category': row[2], 'label_en': row[3],
                     'nsfw_level': row[4], 'actor_min': row[5], 'actor_max': row[6],
                     'requires_penis': bool(row[7]), 'mutex_group': row[8],
                     'review': row[9], 'prompt_support': row[10],
                     'terms': terms, 'rules': rules})
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0


def command_all(args) -> int:
    con = connect(Path(args.db))
    apply_migrations(con)
    ensure_sources(con)
    summary = {
        'lexicon': import_lexicon(con, Path(args.file)),
        'corpus': import_corpus(con, Path(args.dir), args.limit),
        'derive': derive(con, args.min_support, args.max_prompts, args.workers),
        'report': report(con),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Import Civitai prompt corpus + concept catalog')
    parser.add_argument('--db', default=str(DEFAULT_DB))
    sub = parser.add_subparsers(dest='action', required=True)

    p = sub.add_parser('import-lexicon')
    p.add_argument('--file', default=str(DEFAULT_LEXICON))
    p.set_defaults(func=command_import_lexicon)

    p = sub.add_parser('import-corpus')
    p.add_argument('--dir', default=str(DEFAULT_CORPUS))
    p.add_argument('--limit', type=int)
    p.set_defaults(func=command_import_corpus)

    p = sub.add_parser('derive')
    p.add_argument('--min-support', type=int, default=5)
    p.add_argument('--max-prompts', type=int)
    p.add_argument('--workers', type=int, default=1,
                   help='số process song song cho phase match (mặc định 1)')
    p.set_defaults(func=command_derive)

    p = sub.add_parser('refresh-stats', help='tính lại rule stats + mutex conflicts (không match lại prompt)')
    p.set_defaults(func=command_refresh_stats)

    p = sub.add_parser('query', help='tra concept + rule để chọn cho Shot')
    p.add_argument('--key')
    p.add_argument('--category')
    p.add_argument('--text')
    p.add_argument('--limit', type=int, default=50)
    p.set_defaults(func=command_query)

    p = sub.add_parser('all', help='import-lexicon + import-corpus + derive + report')
    p.add_argument('--file', default=str(DEFAULT_LEXICON))
    p.add_argument('--dir', default=str(DEFAULT_CORPUS))
    p.add_argument('--limit', type=int)
    p.add_argument('--min-support', type=int, default=5)
    p.add_argument('--max-prompts', type=int)
    p.add_argument('--workers', type=int, default=1)
    p.set_defaults(func=command_all)

    p = sub.add_parser('report')
    p.set_defaults(func=command_report)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (RuntimeError, OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
