#!/usr/bin/env python3
"""Validate one Anima positive prompt (tag block + prose block).

Checks format and integrity only; content fidelity still needs QA against ShotSpec.
Contract: docs/novel2anima/ANIMA_TAG_PROMPT.md
Research: docs/novel2anima/ANIMA_PROMPT_RESEARCH_2026-12.md
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

FORMAT = 'anima-tag-v1'

SAFETY = ('safe', 'sensitive', 'nsfw', 'explicit')
FRAMING = ('close-up', 'upper body', 'cowboy shot', 'full body', 'wide shot')
ANGLE_HEIGHT = ('from above', 'from below')
# Real tags are preferred. `three-quarter view` and `eye level` are kept for
# backward compatibility with older storyboards; new prompts should put them in prose.
ANGLE_YAW = ('from side', 'three-quarter view', 'from behind', 'dutch angle')
# Anima-Base v1.0 is the reference model: quality tags (masterpiece/best quality/score_*)
# are legal and useful because the base has no aesthetic tuning. Contradictions with the
# content still hurt, so only the negative-side labels and empty aspirational words are
# blocked in the positive block.
QUALITY_TAGS = ('worst quality', 'low quality',
                'ultra detailed', 'ultra-detailed', 'highly detailed',
                'intricate details', '8k', '4k', 'trending on artstation')
SUBJECT_RE = re.compile(r'\b(\d+)(?:girl|boy|other)s?\b', re.I)
CROWD_RE = re.compile(r'\b(\d+)\+(?:girl|boy|other)s?\b', re.I)
MULTIPLE_RE = re.compile(r'\bmultiple (?:girls|boys|others)\b', re.I)
SCORE_RE = re.compile(r'\bscore_\d+\b')
# LoRA trigger words are explicit user-supplied identifiers and may contain underscores.
LORA_TRIGGER_RE = re.compile(r'\bdr_z1gl3r\b')
UNDERSCORE_RE = re.compile(r'[a-z]_[a-z]', re.I)
BBOX_RE = re.compile(r'\[\s*-?\d+\s*,\s*-?\d+\s*,')
WEIGHT_RE = re.compile(r'\([^()]*:\s*\d+(?:\.\d+)?\)')
UNESCAPED_PAREN_RE = re.compile(r'(?<!\\)[()]')
PLACEMENT_RE = re.compile(
    r'\b(left|right|center|centre|middle|foreground|background|behind|front|'
    r'edge|third|near|far|beside|next to|top|bottom)\b', re.I)
MAX_WORDS = 320  # ~550 T5 tokens; detail loss starts near 600


def has_tag(tag_line: str, name: str) -> bool:
    return re.search(rf'(?<![\w-]){re.escape(name)}(?![\w-])', tag_line) is not None


def subject_counts(tag_line: str):
    """Return (exact_count_or_None, count_tag_found, multiple_or_crowd)."""
    total = 0
    found = False
    for match in SUBJECT_RE.finditer(tag_line):
        total += int(match.group(1))
        found = True
    crowd = CROWD_RE.search(tag_line)
    if crowd:
        return int(crowd.group(1)), True, True
    if MULTIPLE_RE.search(tag_line):
        return None, True, True
    return (total if found else None), found, False


def sentence_count(prose: str) -> int:
    return len([s for s in re.split(r'(?<=[.!?])\s+', prose.strip()) if s.strip()])


def validate(text: str) -> list[str]:
    errors = []
    if not text.strip():
        return ['EMPTY_PROMPT']
    if text.lstrip().startswith('```') or text.rstrip().endswith('```'):
        errors.append('CODE_FENCE')
    if '\x00' in text:
        errors.append('NUL_CHARACTER')

    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    tag_line = lines[0] if lines else ''
    prose = ' '.join(lines[1:])
    tags = [t.strip() for t in tag_line.split(',') if t.strip()]

    if len(tags) < 3:
        errors.append('TAG_BLOCK_MISSING')
    if re.search(r'[A-Z]', tag_line):
        errors.append('TAG_UPPERCASE')
    without_scores = LORA_TRIGGER_RE.sub('', SCORE_RE.sub('', tag_line))
    if UNDERSCORE_RE.search(without_scores):
        errors.append('TAG_UNDERSCORE')
    if re.search(r',\S', tag_line) or re.search(r'\s,', tag_line):
        errors.append('TAG_COMMA_SPACING')
    # Literal parentheses must be escaped. Weight groups such as (tag:1.5) are
    # syntax, not literal parentheses, so strip them before the check.
    if UNESCAPED_PAREN_RE.search(WEIGHT_RE.sub('', tag_line)):
        errors.append('TAG_UNESCAPED_PAREN')

    low = tag_line.lower()
    if any(has_tag(low, q) for q in QUALITY_TAGS):
        errors.append('QUALITY_TAG_FORBIDDEN')
    ratings = [s for s in SAFETY if has_tag(low, s)]
    if not ratings:
        errors.append('SAFETY_TAG_MISSING')
    elif len(ratings) > 1:
        errors.append('SAFETY_TAG_CONFLICT')

    count, count_found, multiple = subject_counts(low)
    if not count_found:
        errors.append('SUBJECT_COUNT_MISSING')
    elif count is not None and count > 3:
        errors.append('SUBJECT_COUNT_EXCEEDED')

    solo_focus = has_tag(low, 'solo focus')
    solo = has_tag(low, 'solo') and not solo_focus
    if solo and ((count is not None and count > 1) or multiple):
        errors.append('SOLO_COUNT_CONFLICT')

    framings = [f for f in FRAMING if has_tag(low, f)]
    if not framings:
        errors.append('FRAMING_TAG_MISSING')
    elif len(framings) > 1:
        errors.append('CAMERA_CONFLICT')
    if sum(has_tag(low, a) for a in ANGLE_HEIGHT) > 1:
        errors.append('CAMERA_CONFLICT')
    if sum(has_tag(low, a) for a in ANGLE_YAW) > 1:
        errors.append('CAMERA_CONFLICT')

    if BBOX_RE.search(text):
        errors.append('BBOX_IN_PROMPT')
    if text.lstrip().startswith('{'):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            pass
        else:
            if isinstance(data, dict):
                errors.append('JSON_OBJECT_NOT_PROMPT')
    if len(text.split()) > MAX_WORDS:
        errors.append('TOKEN_BUDGET_EXCEEDED')

    # One prose sentence per positioned subject is the reliable multi-character
    # technique. A group scene gets one sentence per person plus one shared sentence.
    people = count if count is not None else (2 if multiple else 1)
    max_sentences = 3 if people <= 1 else min(people + 1, 4)
    sentences = sentence_count(prose)
    if sentences > max_sentences:
        errors.append('PROSE_TOO_LONG')
    if people > 1:
        if not prose.strip():
            errors.append('PLACEMENT_PROSE_MISSING')
        elif not PLACEMENT_RE.search(prose):
            errors.append('PLACEMENT_PROSE_MISSING')
        elif count is not None and sentences < count:
            errors.append('PLACEMENT_PROSE_INCOMPLETE')
    return errors


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', type=Path)
    p.add_argument('--manifest', type=Path)
    args = p.parse_args()
    data = args.file.read_bytes()
    text = data.decode('utf-8')
    issues = validate(text)
    digest = hashlib.sha256(data).hexdigest()
    if args.manifest:
        manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
        if digest != manifest.get('prompt_sha256'):
            issues.append('SHA256_MISMATCH')
        if manifest.get('format') != FORMAT:
            issues.append('FORMAT_MISMATCH')
    print(json.dumps({'status': 'PASS' if not issues else 'BLOCKED',
                      'prompt_sha256': digest, 'issues': sorted(set(issues))},
                     ensure_ascii=False))
    return 1 if issues else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (UnicodeError, OSError, json.JSONDecodeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(2)
