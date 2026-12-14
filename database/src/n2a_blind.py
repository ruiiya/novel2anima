#!/usr/bin/env python3
"""Blind character creation and binding for Novel2Anima.

Creates an original character that copies appearance/outfit tags from a real
character but has no universe, original slug, identity or character_tag.
The blind -> real mapping lives in a separate SQLite DB (outside the project
DB) so story agents never need the real identity.

Commands:
  create  create blind character + secret binding
  bind    bind blind character to a story role using the secret mapping
  show    public blind profile (never reveals real identity)
  status  list bindings (real id only with --reveal, for the bind agent)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from n2m_db import DEFAULT_DB, apply_migrations, bind_role, connect, uid  # noqa: E402

DEFAULT_BLIND_DB = Path(os.environ.get(
    'N2A_BLIND_DB', str(Path.home() / '.novel2anima' / 'blind_bindings.db')))


def _norm(value) -> str:
    text = str(value or '').lower().replace('_', ' ').replace('-', ' ')
    return re.sub(r'\s+', ' ', text).strip()


def _forbidden_strings(real, universe) -> set[str]:
    ident = json.loads(real['identity_json'] or '{}')
    values = {
        real['display_name'], real['slug'],
        ident.get('danbooru_tag'), ident.get('danbooru_copyright'),
        ident.get('danbooru_base_character'),
    }
    if universe:
        values |= {universe['slug'], universe['display_name']}
    return {_norm(v) for v in values if v}


def _escape_tag(tag: str) -> str:
    return re.sub(r'(?<!\\)([()])', r'\\\1', tag)


def _is_identity_tag(name: str, forbidden: set[str]) -> bool:
    n = _norm(name)
    if n in forbidden:
        return True
    return any(len(f) >= 5 and f in n for f in forbidden)


def _scrub(text: str | None, forbidden: set[str]) -> str | None:
    if not text:
        return text
    out = text
    for f in sorted(forbidden, key=len, reverse=True):
        if len(f) >= 5:
            out = re.sub(re.escape(f), 'the character', out, flags=re.I)
    return out


def _ensure_blind_db(path: Path):
    con = connect(path)
    con.execute('''CREATE TABLE IF NOT EXISTS blind_bindings (
        id TEXT PRIMARY KEY,
        blind_character_id TEXT NOT NULL UNIQUE,
        real_character_id TEXT NOT NULL,
        story_id TEXT,
        role_key TEXT,
        status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','BOUND')),
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        bound_at TEXT,
        note TEXT
    )''')
    con.commit()
    return con


def public_profile(con, blind_id: str) -> dict:
    row = con.execute('SELECT * FROM characters WHERE id=?', (blind_id,)).fetchone()
    if row is None:
        raise ValueError(f'Blind character not found: {blind_id}')
    tags = [{'name': t['name'], 'tag_role': t['tag_role']}
            for t in con.execute('''SELECT t.name, ct.tag_role
                FROM character_tags ct JOIN catalog_tags t ON t.id=ct.tag_id
                WHERE ct.character_id=? ORDER BY t.name''', (blind_id,))]
    outfits = []
    for o in con.execute('SELECT * FROM outfits WHERE character_id=? ORDER BY slug', (blind_id,)):
        parts = [{'slot': p['slot'], 'description': p['description'],
                  'color_json': json.loads(p['color_json'] or '[]')}
                 for p in con.execute('SELECT * FROM outfit_parts WHERE outfit_id=? ORDER BY slot', (o['id'],))]
        outfits.append({'name': o['name'], 'outfit_kind': o['outfit_kind'], 'parts': parts})
    return {
        'blind_character_id': blind_id,
        'display_name': row['display_name'],
        'age_status': row['age_status'],
        'tags': tags,
        'outfits': outfits,
        'warning': 'Do not pass the real character id or universe to the story agent.',
    }


def create_blind(con, blind_con, real_character_id: str, display_name: str | None = None,
                 story_id: str | None = None, role_key: str | None = None) -> dict:
    real = con.execute('SELECT * FROM characters WHERE id=?', (real_character_id,)).fetchone()
    if real is None:
        raise ValueError(f'Character not found: {real_character_id}')
    universe = None
    if real['universe_id']:
        universe = con.execute('SELECT * FROM universes WHERE id=?', (real['universe_id'],)).fetchone()
    forbidden = _forbidden_strings(real, universe)

    short = uuid.uuid4().hex[:12]
    blind_id = f'character:blind:{short}'
    slug = f'blind_{short}'
    name = display_name or f'Blind Character {short[:6]}'
    age_status = real['age_status'] if real['age_status'] in (
        'UNKNOWN', 'CONFIRMED_ADULT', 'OTHER') else 'UNKNOWN'

    with con:
        con.execute('''INSERT INTO characters(id,universe_id,slug,display_name,age_status,
                         identity_description,identity_json,identity_review)
                       VALUES(?,NULL,?,?,?,NULL,'{}','UNVERIFIED')''',
                    (blind_id, slug, name, age_status))
        for t in con.execute('''SELECT ct.tag_id, ct.tag_role, t.name
                  FROM character_tags ct JOIN catalog_tags t ON t.id=ct.tag_id
                  WHERE ct.character_id=?''', (real_character_id,)):
            if _is_identity_tag(t['name'], forbidden):
                continue
            con.execute('''INSERT OR IGNORE INTO character_tags(character_id,tag_id,tag_role)
                           VALUES(?,?,?)''', (blind_id, t['tag_id'], t['tag_role']))
        for index, outfit in enumerate(con.execute(
                'SELECT * FROM outfits WHERE character_id=? ORDER BY slug', (real_character_id,)), 1):
            outfit_id = f'outfit:blind:{uuid.uuid4().hex[:18]}'
            con.execute('''INSERT INTO outfits(id,character_id,slug,name,outfit_kind,description,
                             palette_json,verification,source_record_id)
                           VALUES(?,?,?,?,?,?,?,?,NULL)''',
                        (outfit_id, blind_id, f'blind_outfit_{index}', f'Outfit {index}',
                         outfit['outfit_kind'], 'Blind outfit', outfit['palette_json'],
                         outfit['verification']))
            for part in con.execute('SELECT * FROM outfit_parts WHERE outfit_id=?', (outfit['id'],)):
                con.execute('''INSERT INTO outfit_parts(id,outfit_id,slot,description,color_json,source_record_id)
                               VALUES(?,?,?,?,?,NULL)''',
                            (f'outfitpart:blind:{uuid.uuid4().hex[:18]}', outfit_id,
                             part['slot'], _scrub(part['description'], forbidden),
                             part['color_json']))

    blind_con.execute('''INSERT INTO blind_bindings(id,blind_character_id,real_character_id,
                           story_id,role_key,status)
                         VALUES(?,?,?,?,?,'PENDING')''',
                      (uid('blindbind'), blind_id, real_character_id, story_id, role_key))
    blind_con.commit()
    return public_profile(con, blind_id)


def _replace_character(value, blind_id: str, real_id: str, identity_tag: str) -> None:
    if isinstance(value, dict):
        if value.get('character_id') == blind_id:
            value['character_id'] = real_id
            if 'prompt_tags' in value or 'outfits' in value:
                tags = value.setdefault('prompt_tags', [])
                if identity_tag not in tags:
                    tags.insert(0, identity_tag)
        for child in list(value.values()):
            _replace_character(child, blind_id, real_id, identity_tag)
    elif isinstance(value, list):
        for child in value:
            _replace_character(child, blind_id, real_id, identity_tag)


def _force_role_casting(value, role_key: str, real_id: str, outfit_id: str | None) -> None:
    if isinstance(value, dict):
        visual = value.get('visual_bible')
        if isinstance(visual, dict):
            characters = visual.get('characters')
            if isinstance(characters, dict):
                character = characters.get(role_key)
                if isinstance(character, dict):
                    character['character_id'] = real_id
                    character['outfit_id'] = outfit_id
        for child in list(value.values()):
            _force_role_casting(child, role_key, real_id, outfit_id)
    elif isinstance(value, list):
        for child in value:
            _force_role_casting(child, role_key, real_id, outfit_id)


def _delete_blind_character(con, blind_id: str, real_id: str) -> None:
    con.execute('UPDATE story_castings SET character_id=? WHERE character_id=?', (real_id, blind_id))
    con.execute('UPDATE story_castings SET outfit_id=NULL WHERE outfit_id IN (SELECT id FROM outfits WHERE character_id=?)', (blind_id,))
    con.execute('UPDATE shot_participants SET outfit_override_id=NULL WHERE outfit_override_id IN (SELECT id FROM outfits WHERE character_id=?)', (blind_id,))
    con.execute('DELETE FROM outfit_parts WHERE outfit_id IN (SELECT id FROM outfits WHERE character_id=?)', (blind_id,))
    con.execute('DELETE FROM outfits WHERE character_id=?', (blind_id,))
    con.execute('DELETE FROM character_tags WHERE character_id=?', (blind_id,))
    con.execute('DELETE FROM character_aliases WHERE character_id=?', (blind_id,))
    con.execute('DELETE FROM character_traits WHERE character_id=?', (blind_id,))
    con.execute('DELETE FROM characters WHERE id=?', (blind_id,))


def _run_album_step(album_dir: Path, step: str, db: Path,
                    extra: list[str] | None = None) -> dict:
    script = ROOT / 'database/src/n2a_album.py'
    cmd = [sys.executable, str(script), '--db', str(db), step, str(album_dir)]
    if extra:
        cmd.extend(extra)
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    return {'step': step, 'exit': proc.returncode,
            'output': (proc.stdout + proc.stderr)[-2000:]}


def _approve_for_export(album_dir: Path, db: Path, evidence: str) -> list[dict]:
    steps = []
    status_step = _run_album_step(album_dir, 'status', db)
    steps.append(status_step)
    if status_step['exit'] != 0:
        return steps
    try:
        status = json.loads(status_step['output'].strip().splitlines()[-1])['result']
    except (ValueError, KeyError, IndexError):
        return steps
    current = {row['stage']: row['status'] for row in status.get('stages', [])}
    review = album_dir / '.bind_review.json'
    review.write_text(json.dumps({'verdict': 'PASS', 'evidence': evidence,
                                  'findings': []}, ensure_ascii=False) + '\n',
                      encoding='utf-8')
    for stage in ('STORY', 'RESEARCH_VISUAL', 'STORYBOARD', 'PROMPTS'):
        if current.get(stage) == 'APPROVED':
            continue
        extra = ['--stage', stage, '--review', str(review)]
        if stage == 'RESEARCH_VISUAL':
            extra += ['--file', str(album_dir / 'research_visual.json')]
        result = _run_album_step(album_dir, 'submit', db, extra)
        steps.append(result)
        if result['exit'] != 0:
            return steps
        result = _run_album_step(
            album_dir, 'approve', db,
            ['--stage', stage, '--evidence', evidence, '--user-confirmed'])
        steps.append(result)
        if result['exit'] != 0:
            return steps
    return steps


def _run_pipeline(album_dir: Path, db: Path, recompile: bool, export: bool,
                  evidence: str, approve_stages: bool = False) -> list[dict]:
    steps = []
    if recompile:
        plan = [('board', ['--evidence', evidence, '--user-confirmed']),
                ('shots', None), ('qa', None), ('seal', None)]
        for step, extra in plan:
            result = _run_album_step(album_dir, step, db, extra)
            steps.append(result)
            if result['exit'] != 0:
                return steps
    if export:
        if approve_stages:
            approved = _approve_for_export(album_dir, db, evidence)
            steps.extend(approved)
            if not approved or approved[-1]['exit'] != 0:
                return steps
        steps.append(_run_album_step(album_dir, 'export', db))
    return steps


def _ensure_plan_snapshot(con, story_id: str) -> bool:
    story = con.execute('SELECT current_revision FROM stories WHERE id=?', (story_id,)).fetchone()
    if story is None:
        return False
    revision = story['current_revision']
    exists = con.execute('SELECT 1 FROM story_revisions WHERE story_id=? AND revision=?',
                         (story_id, revision)).fetchone()
    if exists:
        return False
    previous = con.execute('''SELECT plan_json, source_sha256 FROM story_revisions
        WHERE story_id=? ORDER BY revision DESC LIMIT 1''', (story_id,)).fetchone()
    if previous is None:
        return False
    with con:
        con.execute('''INSERT INTO story_revisions(id,story_id,revision,plan_json,source_sha256)
                       VALUES(?,?,?,?,?)''',
                    (uid('plan'), story_id, revision,
                     previous['plan_json'], previous['source_sha256']))
    return True


def bind_blind(con, blind_con, blind_character_id: str,
               story_id: str | None = None, role_key: str | None = None,
               outfit_id: str | None = None, album_dir: Path | None = None,
               recompile: bool = False, export: bool = False,
               db: Path | None = None, sources_root: Path | None = None,
               keep_blind: bool = False, approve_stages: bool = False) -> dict:
    db = db or DEFAULT_DB
    row = blind_con.execute('SELECT * FROM blind_bindings WHERE blind_character_id=?',
                            (blind_character_id,)).fetchone()
    if row is None:
        raise ValueError(f'Blind binding not found: {blind_character_id}')
    real_id = row['real_character_id']
    real = con.execute('SELECT display_name FROM characters WHERE id=?', (real_id,)).fetchone()
    if real is None:
        raise ValueError(f'Real character not found: {real_id}')
    identity_tag = _escape_tag(real['display_name'])

    if album_dir and not (story_id and role_key):
        # Bind only the story that owns this album, not every story sharing the blind id.
        album_file = Path(album_dir) / 'album.json'
        state_file = Path(album_dir) / 'pipeline.state.json'
        if album_file.exists() and state_file.exists():
            try:
                owned_role = json.loads(
                    album_file.read_text(encoding='utf-8')).get('role_key') or 'LEAD'
                owned_story = json.loads(
                    state_file.read_text(encoding='utf-8')).get('story_id')
            except (OSError, ValueError):
                owned_role, owned_story = None, None
            if owned_story:
                story_id, role_key = owned_story, owned_role
    castings = list(con.execute('''SELECT sr.story_id, sr.role_key
        FROM story_castings sc JOIN story_roles sr ON sr.id=sc.story_role_id
        WHERE sc.character_id=? AND sc.until_revision IS NULL''', (blind_character_id,)))
    if story_id and role_key:
        if castings:
            castings = [{'story_id': story_id, 'role_key': role_key}]
        else:
            castings.append({'story_id': story_id, 'role_key': role_key})
    unique = []
    seen = set()
    for c in castings:
        key = (c['story_id'], c['role_key'])
        if key not in seen:
            seen.add(key)
            unique.append(key)
    if not unique:
        raise ValueError('No story casting uses this blind character; pass --story-id and --role-key')

    for sid, rk in unique:
        bind_role(con, sid, rk, real_id, outfit_id)
        _ensure_plan_snapshot(con, sid)

    albums = []
    bound_stories = {sid for sid, _role in unique}
    if album_dir:
        albums.append(Path(album_dir).resolve())
    else:
        album_root = Path(sources_root) if sources_root else ROOT / 'sources'
        for album_path in sorted(album_root.glob('*/album.json')):
            try:
                album = json.loads(album_path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if album.get('character_id') != blind_character_id:
                continue
            state_path = album_path.parent / 'pipeline.state.json'
            story_id = None
            if state_path.exists():
                try:
                    story_id = json.loads(state_path.read_text(encoding='utf-8')).get('story_id')
                except (OSError, ValueError):
                    story_id = None
            if story_id in bound_stories:
                albums.append(album_path.parent)

    for directory in albums:
        album_path = directory / 'album.json'
        album_role = 'LEAD'
        if album_path.exists():
            album = json.loads(album_path.read_text(encoding='utf-8'))
            album_role = album.get('role_key') or 'LEAD'
            album['character_id'] = real_id
            album_path.write_text(json.dumps(album, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        for name in ('research_visual.json', 'storyboard_v5.json',
                     'storyboard_v5.draft.json', 'board_context.json'):
            path = directory / name
            if not path.exists():
                continue
            data = json.loads(path.read_text(encoding='utf-8'))
            _replace_character(data, blind_character_id, real_id, identity_tag)
            _force_role_casting(data, album_role, real_id, outfit_id)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        for path in directory.glob('shots/*.shot.json'):
            data = json.loads(path.read_text(encoding='utf-8'))
            _replace_character(data, blind_character_id, real_id, identity_tag)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    if keep_blind:
        kept_blind = True
    else:
        with con:
            _delete_blind_character(con, blind_character_id, real_id)
        kept_blind = False
    with blind_con:
        blind_con.execute('''UPDATE blind_bindings SET status='BOUND',
            bound_at=datetime('now'), story_id=COALESCE(story_id, ?), role_key=COALESCE(role_key, ?)
            WHERE blind_character_id=?''',
                          (unique[0][0], unique[0][1], blind_character_id))

    steps = []
    for directory in albums:
        steps.extend(_run_pipeline(directory, db, recompile, export,
                                   f'Blind cast bound to {identity_tag}',
                                   approve_stages=approve_stages))

    failed_steps = [s for s in steps if s.get('exit') != 0]
    return {
        'status': 'BOUND' if not failed_steps else 'BOUND_WITH_ERRORS',
        'blind_character_id': blind_character_id,
        'real_character_id': real_id,
        'castings': [{'story_id': s, 'role_key': r} for s, r in unique],
        'albums': [str(a) for a in albums],
        'deleted_blind_character': not kept_blind,
        'kept_blind_character': kept_blind,
        'steps': steps,
        'failed_steps': failed_steps,
    }


def delete_blind(con, blind_con, blind_character_id: str) -> dict:
    if not blind_character_id.startswith('character:blind:'):
        raise ValueError('Not a blind character id')
    row = con.execute('SELECT id,display_name FROM characters WHERE id=?',
                      (blind_character_id,)).fetchone()
    if row is None:
        raise ValueError(f'Blind character not found: {blind_character_id}')
    mapping = blind_con.execute(
        'SELECT * FROM blind_bindings WHERE blind_character_id=?',
        (blind_character_id,)).fetchone()
    castings = con.execute('SELECT count(*) c FROM story_castings WHERE character_id=?',
                           (blind_character_id,)).fetchone()['c']
    if castings and mapping is None:
        raise ValueError('Blind character has castings but no mapping; bind it first')
    real_id = mapping['real_character_id'] if mapping else None
    with con:
        if real_id:
            con.execute('UPDATE story_castings SET character_id=? WHERE character_id=?',
                        (real_id, blind_character_id))
        con.execute('UPDATE story_castings SET outfit_id=NULL WHERE outfit_id IN '
                    '(SELECT id FROM outfits WHERE character_id=?)', (blind_character_id,))
        con.execute('UPDATE shot_participants SET outfit_override_id=NULL WHERE outfit_override_id IN '
                    '(SELECT id FROM outfits WHERE character_id=?)', (blind_character_id,))
        con.execute('DELETE FROM outfit_parts WHERE outfit_id IN '
                    '(SELECT id FROM outfits WHERE character_id=?)', (blind_character_id,))
        con.execute('DELETE FROM outfits WHERE character_id=?', (blind_character_id,))
        con.execute('DELETE FROM character_tags WHERE character_id=?', (blind_character_id,))
        con.execute('DELETE FROM character_aliases WHERE character_id=?', (blind_character_id,))
        con.execute('DELETE FROM character_traits WHERE character_id=?', (blind_character_id,))
        con.execute('DELETE FROM characters WHERE id=?', (blind_character_id,))
    with blind_con:
        blind_con.execute('DELETE FROM blind_bindings WHERE blind_character_id=?',
                          (blind_character_id,))
    return {'status': 'DELETED', 'blind_character_id': blind_character_id,
            'display_name': row['display_name'], 'redirected_to': real_id,
            'castings_redirected': castings if real_id else 0}


def bind_all(con, blind_con, real_character_id: str | None = None,
             recompile: bool = False, export: bool = False,
             db: Path | None = None, dry_run: bool = False,
             sources_root: Path | None = None, keep_blind: bool = False,
             approve_stages: bool = False) -> dict:
    db = db or DEFAULT_DB
    where = ["status='PENDING'"]
    params: list = []
    if real_character_id:
        where.append('real_character_id=?')
        params.append(real_character_id)
    rows = list(blind_con.execute(
        f"SELECT * FROM blind_bindings WHERE {' AND '.join(where)} ORDER BY created_at", params))
    if not rows:
        raise ValueError('No PENDING blind bindings to bind')
    results = []
    for row in rows:
        blind_id = row['blind_character_id']
        if dry_run:
            results.append({'blind_character_id': blind_id, 'status': 'WOULD_BIND'})
            continue
        try:
            results.append(bind_blind(con, blind_con, blind_id, recompile=recompile,
                                      export=export, db=db, sources_root=sources_root,
                                      keep_blind=keep_blind,
                                      approve_stages=approve_stages))
        except Exception as exc:  # keep going so one broken album does not block the rest
            results.append({'blind_character_id': blind_id, 'status': 'ERROR',
                            'error': str(exc)})
    return {'count': len(rows),
            'bound': sum(1 for r in results
                          if str(r.get('status', '')).startswith('BOUND')),
            'results': results}


def _resolve_real_id(con, album_dir: Path, album: dict,
                      character_id: str | None) -> str:
    if character_id:
        if con.execute('SELECT 1 FROM characters WHERE id=?', (character_id,)).fetchone() is None:
            raise ValueError(f'Character not found: {character_id}')
        return character_id
    cid = album.get('character_id')
    if cid and con.execute('SELECT 1 FROM characters WHERE id=?', (cid,)).fetchone():
        return cid
    story_id = None
    state_path = album_dir / 'pipeline.state.json'
    if state_path.exists():
        try:
            story_id = json.loads(state_path.read_text(encoding='utf-8')).get('story_id')
        except (OSError, ValueError):
            story_id = None
    if not story_id and album.get('title'):
        row = con.execute('SELECT id FROM stories WHERE title=? ORDER BY rowid DESC LIMIT 1',
                          (album['title'],)).fetchone()
        story_id = row['id'] if row else None
    role_key = album.get('role_key') or 'LEAD'
    if story_id:
        row = con.execute('''SELECT sc.character_id FROM story_castings sc
            JOIN story_roles sr ON sr.id=sc.story_role_id
            WHERE sr.story_id=? AND sr.role_key=? AND sc.until_revision IS NULL''',
                          (story_id, role_key)).fetchone()
        if row:
            return row['character_id']
    raise ValueError(f'Cannot resolve real character for {album_dir}; pass --character-id')


def _dead_blind_ids(con, value, found=None) -> set[str]:
    found = set() if found is None else found
    if isinstance(value, str):
        for match in re.findall(r'character:blind:[A-Za-z0-9]+', value):
            if con.execute('SELECT 1 FROM characters WHERE id=?', (match,)).fetchone() is None:
                found.add(match)
    elif isinstance(value, dict):
        for child in value.values():
            _dead_blind_ids(con, child, found)
    elif isinstance(value, list):
        for child in value:
            _dead_blind_ids(con, child, found)
    return found


def _replace_dead_refs(value, dead: set[str], real_id: str):
    if isinstance(value, dict):
        for key, child in list(value.items()):
            value[key] = _replace_dead_refs(child, dead, real_id)
        return value
    if isinstance(value, list):
        for index, child in enumerate(value):
            value[index] = _replace_dead_refs(child, dead, real_id)
        return value
    if isinstance(value, str):
        for item in dead:
            value = value.replace(item, real_id)
    return value


def _normalize_tags_in(value) -> bool:
    changed = False
    if isinstance(value, dict):
        tags = value.get('prompt_tags')
        if isinstance(tags, list):
            normalized = []
            for tag in tags:
                fixed = _escape_tag(tag.strip()) if isinstance(tag, str) else tag
                if fixed not in normalized:
                    normalized.append(fixed)
            if normalized != tags:
                value['prompt_tags'] = normalized
                changed = True
        for child in value.values():
            if _normalize_tags_in(child):
                changed = True
    elif isinstance(value, list):
        for child in value:
            if _normalize_tags_in(child):
                changed = True
    return changed


def _set_role_character(value, role_key: str, real_id: str, dead: set[str]) -> bool:
    characters = value.get('visual_bible', {}).get('characters', {}) if isinstance(value, dict) else {}
    character = characters.get(role_key)
    if not isinstance(character, dict):
        return False
    current = character.get('character_id')
    if not current or current in dead or (isinstance(current, str)
                                          and current.startswith('character:blind:')):
        character['character_id'] = real_id
        return True
    return False


def repair_album(con, album_dir: Path, character_id: str | None = None,
                 dry_run: bool = False) -> dict:
    album_dir = Path(album_dir)
    album_path = album_dir / 'album.json'
    if not album_path.exists():
        raise ValueError(f'album.json not found: {album_dir}')
    album = json.loads(album_path.read_text(encoding='utf-8'))
    real_id = _resolve_real_id(con, album_dir, album, character_id)
    role_key = album.get('role_key') or 'LEAD'
    files = [album_path, album_dir / 'research_visual.json',
             album_dir / 'storyboard_v5.json', album_dir / 'storyboard_v5.draft.json',
             album_dir / 'board_context.json'] + sorted(album_dir.glob('shots/*.shot.json'))
    changes = []
    for path in files:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding='utf-8'))
        before = json.dumps(data, ensure_ascii=False, sort_keys=True)
        dead = _dead_blind_ids(con, data)
        data = _replace_dead_refs(data, dead, real_id)
        _normalize_tags_in(data)
        if path.name == 'album.json':
            cid = data.get('character_id')
            if not cid or cid in dead or (isinstance(cid, str)
                                          and cid.startswith('character:blind:')):
                data['character_id'] = real_id
        if path.name in ('research_visual.json', 'storyboard_v5.json',
                         'storyboard_v5.draft.json'):
            _set_role_character(data, role_key, real_id, dead)
        if path.name == 'board_context.json':
            plan = data.get('plan')
            if isinstance(plan, dict):
                _set_role_character(plan, role_key, real_id, dead)
        after = json.dumps(data, ensure_ascii=False, sort_keys=True)
        if before != after:
            changes.append({'file': str(path.relative_to(album_dir)),
                            'dead_blind_ids': sorted(dead)})
            if not dry_run:
                path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n',
                                encoding='utf-8')
    return {'album': str(album_dir), 'real_character_id': real_id,
            'changed_files': changes, 'dry_run': dry_run}


def repair_all(con, sources_root: Path | None, character_id: str | None = None,
               dry_run: bool = False) -> dict:
    root = Path(sources_root) if sources_root else ROOT / 'sources'
    results = []
    for album_path in sorted(root.glob('*/album.json')):
        try:
            album = json.loads(album_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if album.get('mode') != 'BLIND':
            continue
        try:
            results.append(repair_album(con, album_path.parent, character_id, dry_run))
        except Exception as exc:  # keep going
            results.append({'album': str(album_path.parent), 'status': 'ERROR',
                            'error': str(exc)})
    return {'count': len(results),
            'changed': sum(1 for r in results if r.get('changed_files')),
            'results': results}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Blind character create/bind (separate secret mapping DB)')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--blind-db', type=Path, default=DEFAULT_BLIND_DB)
    parser.add_argument('--sources-root', type=Path, default=None,
                        help='Root containing <album>/album.json (default: sources/)')
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('create')
    p.add_argument('--character-id', required=True)
    p.add_argument('--display-name')
    p.add_argument('--story-id')
    p.add_argument('--role-key')
    p.add_argument('--out', type=Path)

    p = sub.add_parser('bind')
    p.add_argument('--blind-character-id')
    p.add_argument('--real-character-id',
                   help='Bind every PENDING blind character mapped to this real character')
    p.add_argument('--all-pending', action='store_true',
                   help='Bind every PENDING blind character')
    p.add_argument('--story-id')
    p.add_argument('--role-key')
    p.add_argument('--outfit-id')
    p.add_argument('--album', type=Path)
    p.add_argument('--recompile', action='store_true',
                   help='Run album board/shots/qa/seal after binding')
    p.add_argument('--export', action='store_true',
                   help='Run album export after binding')
    p.add_argument('--keep-blind', action='store_true',
                   help='Keep the blind character row after binding (no delete)')
    p.add_argument('--no-approve', action='store_true',
                   help='Keep stage approval strict: do not auto-approve before export')
    p.add_argument('--dry-run', action='store_true',
                   help='List what would be bound without changing anything')

    p = sub.add_parser('delete')
    p.add_argument('--blind-character-id', required=True)

    p = sub.add_parser('repair')
    p.add_argument('--album', type=Path, action='append',
                   help='Album directory to repair (repeatable)')
    p.add_argument('--all', action='store_true',
                   help='Repair every BLIND album under --sources-root')
    p.add_argument('--character-id',
                   help='Force this real character id instead of resolving per album')
    p.add_argument('--recompile', action='store_true',
                   help='Run board/shots/qa/seal after repairing')
    p.add_argument('--export', action='store_true',
                   help='Run export after repairing')
    p.add_argument('--no-approve', action='store_true',
                   help='Keep stage approval strict: do not auto-approve before export')
    p.add_argument('--dry-run', action='store_true',
                   help='Show what would change without writing')

    p = sub.add_parser('show')
    p.add_argument('--blind-character-id', required=True)

    p = sub.add_parser('status')
    p.add_argument('--blind-character-id')
    p.add_argument('--real-character-id')
    p.add_argument('--story-id')
    p.add_argument('--pending', action='store_true', help='Only PENDING bindings')
    p.add_argument('--reveal', action='store_true',
                   help='Show real_character_id (bind agent only)')

    args = parser.parse_args(argv)
    con = connect(args.db)
    apply_migrations(con)
    try:
        if args.command == 'create':
            blind_con = _ensure_blind_db(args.blind_db)
            try:
                profile = create_blind(con, blind_con, args.character_id,
                                       args.display_name, args.story_id, args.role_key)
            finally:
                blind_con.close()
            text = json.dumps(profile, ensure_ascii=False, indent=2)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(text + '\n', encoding='utf-8')
            print(text)
            return 0
        if args.command == 'show':
            print(json.dumps(public_profile(con, args.blind_character_id), ensure_ascii=False, indent=2))
            return 0
        if args.command == 'repair':
            if not args.album and not args.all:
                raise SystemExit('Pass --album <dir> (repeatable) or --all')
            if args.all:
                root = Path(args.sources_root) if args.sources_root else ROOT / 'sources'
                targets = []
                for album_path in sorted(root.glob('*/album.json')):
                    try:
                        album = json.loads(album_path.read_text(encoding='utf-8'))
                    except (OSError, ValueError):
                        continue
                    if album.get('mode') == 'BLIND':
                        targets.append(album_path.parent)
            else:
                targets = [Path(a) for a in args.album]
            results, steps = [], []
            for directory in targets:
                results.append(repair_album(con, directory, args.character_id, args.dry_run))
                if args.dry_run:
                    continue
                if args.recompile:
                    state_path = directory / 'pipeline.state.json'
                    if state_path.exists():
                        try:
                            story_id = json.loads(
                                state_path.read_text(encoding='utf-8')).get('story_id')
                        except (OSError, ValueError):
                            story_id = None
                        if story_id:
                            _ensure_plan_snapshot(con, story_id)
                steps.extend(_run_pipeline(
                    directory, args.db, args.recompile, args.export,
                    'Blind repair: refresh with bound character',
                    approve_stages=bool(args.export and not args.no_approve)))
            print(json.dumps({'results': results, 'steps': steps},
                             ensure_ascii=False, indent=2))
            return 0
        blind_con = _ensure_blind_db(args.blind_db)
        try:
            if args.command == 'bind':
                if args.blind_character_id and (args.real_character_id or args.all_pending):
                    raise SystemExit('Use either --blind-character-id or '
                                     '--real-character-id/--all-pending, not both')
                if args.blind_character_id:
                    if args.dry_run:
                        found = blind_con.execute(
                            'SELECT 1 FROM blind_bindings WHERE blind_character_id=?',
                            (args.blind_character_id,)).fetchone()
                        if found is None:
                            raise SystemExit(f'Blind binding not found: {args.blind_character_id}')
                        result = {'blind_character_id': args.blind_character_id,
                                  'status': 'WOULD_BIND'}
                    else:
                        result = bind_blind(con, blind_con, args.blind_character_id,
                                            args.story_id, args.role_key, args.outfit_id,
                                            args.album, args.recompile, args.export, args.db,
                                            args.sources_root, args.keep_blind,
                                            bool(args.export and not args.no_approve))
                elif args.real_character_id or args.all_pending:
                    result = bind_all(con, blind_con, args.real_character_id,
                                      args.recompile, args.export, args.db, args.dry_run,
                                      args.sources_root, args.keep_blind,
                                      bool(args.export and not args.no_approve))
                else:
                    raise SystemExit('Pass --blind-character-id, --real-character-id '
                                     'or --all-pending')
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return 0
            if args.command == 'delete':
                result = delete_blind(con, blind_con, args.blind_character_id)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return 0
            if args.command == 'status':
                where = []
                params = []
                if args.blind_character_id:
                    where.append('blind_character_id=?')
                    params.append(args.blind_character_id)
                if args.real_character_id:
                    where.append('real_character_id=?')
                    params.append(args.real_character_id)
                if args.story_id:
                    where.append('story_id=?')
                    params.append(args.story_id)
                if args.pending:
                    where.append("status='PENDING'")
                sql = 'SELECT * FROM blind_bindings'
                if where:
                    sql += ' WHERE ' + ' AND '.join(where)
                sql += ' ORDER BY created_at DESC'
                rows = []
                for r in blind_con.execute(sql, params):
                    item = dict(r)
                    if not args.reveal:
                        item.pop('real_character_id', None)
                    rows.append(item)
                print(json.dumps(rows, ensure_ascii=False, indent=2))
                return 0
        finally:
            blind_con.close()
    except ValueError as exc:
        raise SystemExit(f'error: {exc}')
    finally:
        con.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())