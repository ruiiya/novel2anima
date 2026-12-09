#!/usr/bin/env python3
"""Thu metadata toàn bộ ảnh Civitai của một model/version (không tải ảnh).

- Đi hết cursor của /api/v1/images, không dừng ở trang đầu.
- Resume được sau khi đứt: state.json + seen.txt.
- Retry 429/5xx/503 theo Retry-After; xử lý cursor hết hiệu lực.
- Chỉ lưu metadata: prompt, negativePrompt, params, model/LoRA refs; bỏ URL ảnh.

Hợp đồng: docs/novel2anima/CONCEPT_CATALOG.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = 'https://civitai.com/api/v1'
DEFAULT_OUT = Path('database') / 'imports' / 'civitai'
USER_AGENT = 'novel2anima-civitai-collector/1.0 (+metadata only; no images)'
PAGE_LIMIT = 200
DROP_KEYS = {'url', 'thumbnail'}
RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8')
    os.replace(tmp, path)


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def api_get(path: str, params: dict, timeout: int = 90, retries: int = 8) -> dict:
    query = urllib.parse.urlencode(params, safe='')
    url = f'{API}{path}?{query}'
    headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}
    token = os.environ.get('CIVITAI_API_TOKEN')
    if token:
        headers['Authorization'] = f'Bearer {token}'
    last_error = None
    for attempt in range(retries + 1):
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read()
                return json.loads(body.decode('utf-8'))
        except urllib.error.HTTPError as exc:
            last_error = exc
            body = ''
            try:
                body = exc.read().decode('utf-8', 'replace')
            except Exception:
                pass
            if exc.code in RETRY_STATUS and attempt < retries:
                retry_after = exc.headers.get('Retry-After') if exc.headers else None
                delay = int(retry_after) if retry_after and retry_after.isdigit() else min(2 ** attempt, 60)
                time.sleep(delay)
                continue
            if exc.code == 400 and 'cursor' in body.lower() and attempt < retries:
                raise CursorInvalid(body) from exc
            raise RuntimeError(f'HTTP {exc.code} for {url}: {body[:300]}') from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(min(2 ** attempt, 60))
                continue
            raise RuntimeError(f'Network failed for {url}: {exc}') from exc
    raise RuntimeError(f'Fetch failed for {url}: {last_error}')


class CursorInvalid(RuntimeError):
    pass


def normalize_image(item: dict) -> dict:
    record = {k: v for k, v in item.items() if k not in DROP_KEYS}
    meta = record.get('meta') or {}
    if isinstance(meta, dict):
        # Giữ nguyên toàn bộ meta (prompt đầy đủ, không cắt), chỉ bỏ URL ảnh nếu có.
        meta = {k: v for k, v in meta.items() if k not in DROP_KEYS}
        record['meta'] = meta
        record['meta_keys'] = sorted(meta.keys())
        record['has_prompt'] = bool(meta.get('prompt'))
    else:
        record['meta'] = None
        record['meta_keys'] = []
        record['has_prompt'] = False
    record['collected_at'] = now_iso()
    return record


def version_dir(out: Path, model_id: int, version_id: int) -> Path:
    return out / f'model-{model_id}' / f'version-{version_id}'


def load_seen(path: Path) -> set[int]:
    seen = set()
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line.isdigit():
                seen.add(int(line))
    return seen


def walk_version(model: dict, version: dict, out: Path, nsfw: str, delay: float,
                 max_pages: int | None, limit: int = PAGE_LIMIT) -> dict:
    model_id = int(model['id'])
    version_id = int(version['id'])
    target = version_dir(out, model_id, version_id)
    target.mkdir(parents=True, exist_ok=True)
    images_path = target / 'images.jsonl'
    state_path = target / 'state.json'
    seen_path = target / 'seen.txt'
    state = load_json(state_path, {'pages': 0, 'count': 0, 'done': False, 'cursor': None,
                                   'started_at': now_iso(), 'last_error': None})
    seen = load_seen(seen_path)
    if state.get('done') and not state.get('force'):
        return {'model_id': model_id, 'version_id': version_id, 'status': 'ALREADY_DONE',
                'count': state.get('count'), 'pages': state.get('pages'), 'dir': str(target)}

    cursor = state.get('cursor')
    pages = int(state.get('pages') or 0)
    count = int(state.get('count') or 0)
    recent_cursors = set()
    restarts = 0
    with images_path.open('a', encoding='utf-8') as images, seen_path.open('a', encoding='utf-8') as seen_file:
        while True:
            if max_pages is not None and pages >= max_pages:
                state.update({'pages': pages, 'count': count, 'cursor': cursor,
                              'done': False, 'updated_at': now_iso()})
                atomic_write(state_path, json.dumps(state, ensure_ascii=False, indent=2) + '\n')
                return {'model_id': model_id, 'version_id': version_id, 'status': 'PAGE_LIMIT',
                        'count': count, 'pages': pages, 'dir': str(target)}
            params = {'modelVersionId': version_id, 'limit': limit, 'withMeta': 'true',
                      'nsfw': nsfw, 'sort': 'Newest'}
            if cursor:
                params['cursor'] = cursor
            try:
                payload = api_get('/images', params)
            except CursorInvalid:
                restarts += 1
                if restarts > 3:
                    raise
                state['last_error'] = 'cursor_invalid_restart'
                atomic_write(state_path, json.dumps(state, ensure_ascii=False, indent=2) + '\n')
                cursor = None
                continue
            items = payload.get('items') or []
            new = 0
            for item in items:
                image_id = item.get('id')
                if image_id in seen:
                    continue
                record = normalize_image(item)
                images.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n')
                images.flush()
                seen.add(image_id)
                seen_file.write(str(image_id) + '\n')
                seen_file.flush()
                new += 1
            pages += 1
            count += new
            metadata = payload.get('metadata') or {}
            next_cursor = metadata.get('nextCursor')
            state.update({'pages': pages, 'count': count, 'cursor': next_cursor,
                          'done': next_cursor is None, 'updated_at': now_iso(),
                          'last_error': None, 'items_total': len(items), 'new_total': count})
            atomic_write(state_path, json.dumps(state, ensure_ascii=False, indent=2) + '\n')
            if not next_cursor:
                break
            if next_cursor in recent_cursors:
                state['last_error'] = 'cursor_repeated_stop'
                atomic_write(state_path, json.dumps(state, ensure_ascii=False, indent=2) + '\n')
                break
            recent_cursors.add(next_cursor)
            if len(recent_cursors) > 20:
                recent_cursors.pop()
            cursor = next_cursor
            if delay:
                time.sleep(delay)

    summary = {'model_id': model_id, 'version_id': version_id, 'model_name': model.get('name'),
               'version_name': version.get('name'), 'base_model': version.get('baseModel'),
               'status': 'COMPLETE', 'count': count, 'pages': pages,
               'images_file': str(images_path), 'finished_at': now_iso()}
    atomic_write(target / 'manifest.json', json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    return summary


def fetch_model(model_id: int) -> dict:
    payload = api_get(f'/models/{model_id}', {})
    if not payload.get('id'):
        raise RuntimeError(f'Model {model_id} not found')
    return payload


def save_model(model: dict, out: Path) -> Path:
    target = out / f'model-{int(model["id"])}' / 'model.json'
    atomic_write(target, json.dumps(model, ensure_ascii=False, indent=2) + '\n')
    return target


def command_model(args) -> int:
    out = Path(args.out)
    model = fetch_model(args.model_id)
    model_path = save_model(model, out)
    versions = model.get('modelVersions') or []
    if args.version_id:
        versions = [v for v in versions if int(v['id']) in set(args.version_id)]
    results = []
    for version in versions:
        print(f"walking model {model['id']} version {version['id']} ({version.get('name')})...", flush=True)
        summary = walk_version(model, version, out, args.nsfw, args.delay, args.max_pages, args.limit)
        print(json.dumps(summary, ensure_ascii=False), flush=True)
        results.append(summary)
    print(json.dumps({'model': model['id'], 'model_file': str(model_path),
                      'versions': results}, ensure_ascii=False, indent=2))
    return 0


def command_version(args) -> int:
    out = Path(args.out)
    payload = api_get(f'/model-versions/{args.version_id}', {})
    model_id = int(payload.get('modelId') or args.model_id or 0)
    model = {'id': model_id, 'name': payload.get('name'), 'modelVersions': [payload]}
    save_model(model, out)
    summary = walk_version(model, payload, out, args.nsfw, args.delay, args.max_pages, args.limit)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def command_status(args) -> int:
    out = Path(args.out)
    rows = []
    for state_path in sorted(out.glob('model-*/version-*/state.json')):
        state = load_json(state_path, {})
        rows.append({'dir': str(state_path.parent), 'pages': state.get('pages'),
                     'count': state.get('count'), 'done': state.get('done'),
                     'cursor': state.get('cursor'), 'last_error': state.get('last_error'),
                     'updated_at': state.get('updated_at')})
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Civitai metadata collector (full cursor walk)')
    parser.add_argument('--out', default=str(DEFAULT_OUT))
    sub = parser.add_subparsers(dest='action', required=True)

    for name in ('model', 'version'):
        p = sub.add_parser(name)
        if name == 'model':
            p.add_argument('--model-id', type=int, required=True)
            p.add_argument('--version-id', type=int, action='append', default=None,
                           help='giới hạn ở version cụ thể (mặc định: tất cả version)')
            p.set_defaults(func=command_model)
        else:
            p.add_argument('--version-id', type=int, required=True)
            p.add_argument('--model-id', type=int)
            p.set_defaults(func=command_version)
        p.add_argument('--nsfw', default='X', choices=['None', 'Soft', 'Mature', 'X'])
        p.add_argument('--delay', type=float, default=1.5)
        p.add_argument('--limit', type=int, default=PAGE_LIMIT)
        p.add_argument('--max-pages', type=int)

    p = sub.add_parser('status')
    p.set_defaults(func=command_status)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (RuntimeError, OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
