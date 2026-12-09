#!/usr/bin/env python3
"""Parse Anima/Civitai prompts into tag segments, sentences and metadata.

Chỉ phân tích văn bản prompt (metadata). Không tải ảnh, không gọi model.
Hợp đồng: docs/novel2anima/CONCEPT_CATALOG.md
"""
from __future__ import annotations

import re

LORA_RE = re.compile(r'<lora:([^>]+)>', re.I)
ARTIST_RE = re.compile(r'(?<![\w@])@[A-Za-z0-9_.\-]+')
WEIGHT_RE = re.compile(r'^\((.*):\s*([0-9]*\.?[0-9]+)\s*\)$', re.S)
TAG_SPLIT_RE = re.compile(r'[,;\n]+')
SCORE_RE = re.compile(r'^score_\d$', re.I)
YEAR_RE = re.compile(r'^year \d{4}$', re.I)

META_TAGS = {
    'masterpiece', 'best quality', 'good quality', 'normal quality', 'high quality',
    'amazing quality', 'great quality', 'perfect quality', 'very high quality',
    'worst quality', 'low quality', 'highres', 'absurdres', 'very absurdres', 'lowres',
    'ultra detailed', 'ultra-detailed', 'very detailed', 'extremely detailed', 'detailed',
    'very aesthetic', 'aesthetic', 'newest', 'recent', 'mid', 'early',
    'old', 'anime screenshot', 'official art', 'anime coloring', 'clean lineart',
    'flat colors', 'soft cel shading', '8k', '4k', 'hd', 'uhd', 'raw photo', 'photorealistic',
    'photo', 'artstation', 'trending on artstation', 'intricate details',
    'sharp focus', 'depth of field', 'bokeh', 'jpeg artifacts', 'blurry', 'watermark',
    'signature', 'artist name', 'censored', 'uncensored', 'mosaic censoring', 'bar censor',
    'high resolution', 'smooth quality', 'high detail', 'rendered', 'very awa',
    'sexually suggestive', 'rating explicit', 'sexy', '2k', '4k', '8k', 'hi-res', 'hi res',
    'ultra quality', 'colorful', 'painterly', 'brushstroke', 'impasto', 'impressionism',
    'bloom', 'high contrast', 'beautiful aesthetic', 'best background',
    'transparent background', 'studio-quality', 'high detail materials',
    'warm color grading', 'perfect anatomy', 'source anime', 'subtle body sheen',
    'hdr', 'sharp lines', 'sound effects', 'hentai comic depictions of body parts',
    'emphasizing her face', 'beautiful face', 'retro', 'ambient light',
    'hyper-real aesthetic', 'cute', 'white male',
    'twin drills', 'bob cut', 'hime cut', 'twin braids', 'two side up', 'dreadlocks',
    'expressiveh', 'random nsfw poses', '4hr1', 'shduwu', 'mhc4ttyn0ir', 'c0n5e1t',
    'perfect hands', '8k resolution', 'masterwork masterpiece', 'and sound effects', 'vibrant',
}
QUALITY_RE = re.compile(r'^(?:amazing|great|perfect|best|good|normal|high|very high|worst|low) quality$', re.I)
SCORE_EXTRA_RE = re.compile(r'^(?:score\s+\d{4}|score\s+\d+\s+up|score_\d+|2k|4k|8k|hi-res|hi res)$', re.I)
SAFETY_TAGS = {'safe', 'sensitive', 'nsfw', 'explicit', 'questionable'}
PRONOUNS = {'she', 'he', 'her', 'his', 'they', 'their', 'them', 'him', 'it', 'its', 'we', 'you'}
AUX = {'is', 'are', 'was', 'were', 'has', 'have', 'had', 'be', 'being', 'been', 'will', 'would',
       'can', 'could', 'does', 'do', 'did', 'while', 'as'}
VERB_HINT_RE = re.compile(
    r'\b(?:is|are|was|were|has|have|had|while|as|into|onto|against|under|over|near|behind|'
    r'[a-z]+(?:s|ed|ing))\b', re.I)
SENTENCE_END_RE = re.compile(r'[.!?]["\')\]]?$')


def clean_text(value: str) -> str:
    return (value or '').replace('\r\n', '\n').replace('\r', '\n').strip()


def normalize_term(value: str) -> str:
    term = (value or '').strip().lower()
    if re.fullmatch(r'score[ _]\d', term):
        return 'score_' + term[-1]
    term = term.replace('\\(', '(').replace('\\)', ')')
    term = re.sub(r'^[\[(]+', '', term)
    term = re.sub(r'[\])]+$', '', term)
    term = re.sub(r'\s*:\s*[0-9]+(\.[0-9]+)?$', '', term)
    term = term.replace('_', ' ')
    term = re.sub(r'\s+', ' ', term).strip(' ,.;')
    return term


def extract_weight(raw: str) -> tuple[str, float, int]:
    """Trả về (phần lõi, weight, độ sâu ngoặc).

    (tag:1.2) -> weight 1.2; ((tag)) -> 1.21; ((tag:1.2)) -> 1.32.
    """
    depth = 0
    text = raw.strip()
    while text.startswith('(') and text.endswith(')'):
        inner = text[1:-1]
        if inner.count('(') != inner.count(')'):
            break
        depth += 1
        text = inner.strip()
    weight = 1.0
    explicit = False
    match = re.match(r'^(.*?):\s*([0-9]*\.?[0-9]+)$', text, re.S)
    if match:
        text = match.group(1).strip()
        try:
            weight = float(match.group(2))
            explicit = True
        except ValueError:
            weight = 1.0
    if explicit:
        weight *= 1.1 ** max(depth - 1, 0)
    elif depth:
        weight = 1.1 ** depth
    return text, round(weight, 3), depth


def is_meta_tag(term: str) -> bool:
    low = normalize_term(term)
    if low in META_TAGS or low in SAFETY_TAGS:
        return True
    if (SCORE_RE.match(low) or YEAR_RE.match(low) or QUALITY_RE.match(low)
            or SCORE_EXTRA_RE.match(low)):
        return True
    return False


def is_sentence(text: str) -> bool:
    stripped = (text or '').strip()
    if not stripped:
        return False
    words = re.findall(r"[A-Za-z0-9'\-]+", stripped)
    if len(words) < 3:
        return False
    low = ' '.join(w.lower() for w in words)
    has_pronoun = any(w.lower() in PRONOUNS for w in words)
    has_aux = any(w.lower() in AUX for w in words)
    if has_pronoun and has_aux:
        return True
    if SENTENCE_END_RE.search(stripped) and len(words) >= 4:
        return True
    if len(words) >= 7 and VERB_HINT_RE.search(low):
        return True
    if len(words) >= 9:
        return True
    return False


def split_segments(text: str) -> list[str]:
    """Tách theo phẩy/xuống dòng nhưng tôn trọng ngoặc — tag như (x:1.2) không bị cắt."""
    segments, buffer = [], []
    depth = 0
    for char in text:
        if char == '(':
            depth += 1
        elif char == ')' and depth > 0:
            depth -= 1
        if char in ',;\n' and depth == 0:
            segments.append(''.join(buffer))
            buffer = []
        else:
            buffer.append(char)
    segments.append(''.join(buffer))
    return [segment.strip() for segment in segments if segment.strip()]


def expand_tag_group(raw: str) -> list[str]:
    """Tách group dạng (tag1, tag2:1.2) thành từng tag, giữ weight.

    Không tách nếu bên trong là câu natural language hoặc có ngoặc lồng phức tạp.
    """
    text = (raw or '').strip()
    if not (text.startswith('(') and text.endswith(')')):
        return [text]
    inner = text[1:-1].strip()
    if not inner or inner.count('(') != inner.count(')'):
        return [text]
    parts = split_segments(inner)
    if len(parts) < 2:
        return [text]
    if any(is_sentence(part) or len(part.split()) > 8 for part in parts):
        return [text]
    weight = None
    match = re.match(r'^(.*):\s*([0-9]*\.?[0-9]+)$', parts[-1], re.S)
    if match:
        parts[-1] = match.group(1).strip()
        weight = match.group(2)
    if weight:
        return [f'({part}:{weight})' for part in parts]
    return parts


def parse_prompt(text: str) -> dict:
    prompt = clean_text(text)
    loras = []
    for match in LORA_RE.finditer(prompt):
        body = match.group(1)
        name, _, weight = body.rpartition(':')
        if not name:
            name, weight = body, '1.0'
        try:
            weight_value = float(weight)
        except ValueError:
            weight_value = 1.0
        loras.append({'name': name.strip(), 'weight': weight_value, 'raw': match.group(0)})
    stripped = LORA_RE.sub(' ', prompt)
    artists = ARTIST_RE.findall(stripped)
    stripped = ARTIST_RE.sub(' ', stripped)

    tags, sentences, meta = [], [], []
    position = 0
    for raw_segment in split_segments(stripped):
      for group_piece in expand_tag_group(raw_segment):
        for piece in re.split(r'(?<=[.!?])\s+', group_piece.strip()):
            raw = piece.strip()
            if not raw:
                continue
            position += 1
            if is_sentence(raw):
                sentences.append({'text': re.sub(r'\s+', ' ', raw).strip(),
                                  'position': position})
                continue
            core, weight, depth = extract_weight(raw)
            term = normalize_term(core)
            if not term:
                continue
            if is_meta_tag(term):
                meta.append({'term': term, 'raw': raw, 'position': position})
                continue
            tags.append({'term': term, 'raw': raw, 'weight': weight, 'depth': depth,
                         'position': position})

    return {
        'prompt': prompt,
        'tags': tags,
        'sentences': sentences,
        'meta_tags': meta,
        'loras': loras,
        'artists': artists,
        'tag_terms': [t['term'] for t in tags],
    }


def subject_counts(terms) -> dict:
    """Đếm số người từ tag subject count (1girl, 1boy, 2girls, multiple boys...)."""
    girls = boys = others = 0
    multiple = False
    solo = False
    solo_focus = False
    for term in terms:
        low = normalize_term(term)
        if low == 'solo':
            solo = True
        elif low == 'solo focus':
            solo_focus = True
        match = re.match(r'^(\d+)\s*(girl|boy|other)s?$', low)
        if match:
            count = int(match.group(1))
            kind = match.group(2)
            if kind == 'girl':
                girls += count
            elif kind == 'boy':
                boys += count
            else:
                others += count
            continue
        if re.match(r'^multiple\s+(girl|boy|other)s?$', low):
            multiple = True
    total = girls + boys + others
    return {'girls': girls, 'boys': boys, 'others': others, 'total': total,
            'multiple': multiple, 'solo': solo, 'solo_focus': solo_focus}


def term_pattern(term: str) -> re.Pattern:
    escaped = re.escape(term).replace(r'\ ', r'[\s_]+')
    return re.compile(rf'(?<![\w]){escaped}(?![\w])', re.I)


def build_term_index(lexicon: dict) -> list[tuple[str, str, str]]:
    """[(term, concept_key, term_kind)] sắp xếp dài trước để match không chồng lấn."""
    rows = []
    for concept in lexicon.get('concepts', []):
        key = concept['key']
        terms = [(concept.get('label_en') or key, 'CANONICAL')]
        terms += [(t, 'ALIAS') for t in concept.get('terms', [])]
        terms += [(t, 'TRIGGER') for t in concept.get('triggers', [])]
        terms += [(t, 'NEGATIVE') for t in concept.get('negatives', [])]
        for term, kind in terms:
            normalized = normalize_term(term)
            if normalized:
                rows.append((normalized, key, kind))
    rows.sort(key=lambda row: (-len(row[0]), row[0]))
    return rows


def match_text(text: str, term_index, used=None) -> list[dict]:
    matches = []
    low = ' ' + normalize_term(text) + ' '
    for term, key, kind in term_index:
        if used and (key, term) in used:
            continue
        pattern = term_pattern(term)
        if pattern.search(low):
            matches.append({'concept': key, 'term': term, 'kind': kind})
            if used is not None:
                used.add((key, term))
    return matches


def extract_concept_matches(parsed: dict, term_index) -> list[dict]:
    """Match concept trên tag (ưu tiên exact) và trên câu natural language."""
    found = {}
    used = set()
    for tag in parsed['tags']:
        term = tag['term']
        for candidate, key, kind in term_index:
            if term == candidate:
                if key not in found:
                    found[key] = {'concept': key, 'term': candidate, 'kind': kind,
                                  'source': 'tag', 'position': tag['position'],
                                  'weight': tag['weight'], 'text': tag['raw']}
                used.add((key, candidate))
                break
    for sentence in parsed['sentences']:
        for hit in match_text(sentence['text'], term_index, used):
            key = hit['concept']
            if key not in found:
                found[key] = {'concept': key, 'term': hit['term'], 'kind': hit['kind'],
                              'source': 'natural', 'position': sentence['position'],
                              'weight': 1.0, 'text': sentence['text']}
    return list(found.values())
