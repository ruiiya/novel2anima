import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'database/src'))

from n2m_db import add_role, apply_migrations, bind_role, connect, create_story  # noqa: E402
from n2a_blind import _ensure_blind_db, bind_blind, create_blind, public_profile  # noqa: E402


class BlindCastTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / 'main.db'
        self.blind_db = self.root / 'blind.db'
        self.con = connect(self.db)
        apply_migrations(self.con)
        self.con.execute("INSERT INTO universes(id,slug,display_name) VALUES('u1','blue_archive','Blue Archive')")
        self.con.execute("""INSERT INTO characters(id,universe_id,slug,display_name,age_status,
                              identity_json,identity_review)
                            VALUES('c1','u1','karin_blue_archive','karin (blue archive)','UNKNOWN',
                              '{"danbooru_tag":"karin_(blue_archive)","danbooru_copyright":"blue_archive"}',
                              'UNVERIFIED')""")
        for tag_id, name in [('t1', '1girl'), ('t2', 'black_hair'), ('t3', 'karin_(blue_archive)'),
                             ('t4', 'blue_archive'), ('t5', 'halo')]:
            self.con.execute("INSERT INTO catalog_tags(id,namespace,name) VALUES(?, 'danbooru', ?)",
                             (tag_id, name))
            self.con.execute("""INSERT INTO character_tags(character_id,tag_id,tag_role)
                                VALUES('c1', ?, 'APPEARANCE_CANDIDATE')""", (tag_id,))
        self.con.execute("""INSERT INTO outfits(id,character_id,slug,name,outfit_kind,
                             palette_json,verification)
                            VALUES('o1','c1','bunny','Bunny','VARIANT','[]','UNVERIFIED')""")
        self.con.execute("""INSERT INTO outfit_parts(id,outfit_id,slot,description,color_json)
                            VALUES('p1','o1','top','black leotard','[]')""")
        self.con.commit()
        self.blind_con = _ensure_blind_db(self.blind_db)

    def tearDown(self):
        self.blind_con.close()
        self.con.close()
        self.tmp.cleanup()

    def _create(self):
        return create_blind(self.con, self.blind_con, 'c1')

    def test_create_blind_redacts_identity(self):
        profile = self._create()
        blind_id = profile['blind_character_id']
        row = self.con.execute('SELECT * FROM characters WHERE id=?', (blind_id,)).fetchone()
        self.assertIsNone(row['universe_id'])
        self.assertTrue(row['slug'].startswith('blind_'))
        self.assertEqual(row['identity_json'], '{}')
        self.assertEqual(row['identity_review'], 'UNVERIFIED')
        self.assertNotEqual(row['display_name'], 'karin (blue archive)')

        tags = {t['name'] for t in self.con.execute('''SELECT t.name FROM character_tags ct
                    JOIN catalog_tags t ON t.id=ct.tag_id WHERE ct.character_id=?''', (blind_id,))}
        self.assertIn('black_hair', tags)
        self.assertIn('1girl', tags)
        self.assertNotIn('karin_(blue_archive)', tags)
        self.assertNotIn('blue_archive', tags)

        blob = json.dumps(profile, ensure_ascii=False)
        self.assertNotIn('c1', blob)
        self.assertNotIn('blue archive', blob.lower())
        self.assertNotIn('karin', blob.lower())
        self.assertEqual(profile['outfits'][0]['name'], 'Outfit 1')

    def test_bind_redirects_and_deletes_blind(self):
        profile = self._create()
        blind_id = profile['blind_character_id']
        story_id = create_story(self.con, 'test', 'BLIND', 'text', ['nsfw'])
        add_role(self.con, story_id, 'LEAD', 'blind lead')
        bind_role(self.con, story_id, 'LEAD', blind_id)

        album = self.root / 'sources' / 'test_album'
        album.mkdir(parents=True)
        (album / 'album.json').write_text(json.dumps({'character_id': blind_id, 'role_key': 'LEAD'}), encoding='utf-8')
        (album / 'research_visual.json').write_text(json.dumps({
            'visual_bible': {'characters': {'LEAD': {
                'character_id': blind_id, 'prompt_tags': ['1girl', 'black hair']}}}
        }), encoding='utf-8')

        result = bind_blind(self.con, self.blind_con, blind_id, album_dir=album)
        self.assertEqual(result['status'], 'BOUND')
        self.assertTrue(result['deleted_blind_character'])
        self.assertEqual(self.con.execute('SELECT count(*) FROM characters WHERE id=?', (blind_id,)).fetchone()[0], 0)
        self.assertEqual(self.con.execute(
            'SELECT count(*) FROM story_castings WHERE character_id=?', (blind_id,)).fetchone()[0], 0)
        active = self.con.execute('''SELECT character_id FROM story_castings
                                     WHERE until_revision IS NULL''').fetchone()
        self.assertEqual(active['character_id'], 'c1')
        album_data = json.loads((album / 'album.json').read_text(encoding='utf-8'))
        self.assertEqual(album_data['character_id'], 'c1')
        research = json.loads((album / 'research_visual.json').read_text(encoding='utf-8'))
        lead = research['visual_bible']['characters']['LEAD']
        self.assertEqual(lead['character_id'], 'c1')
        self.assertEqual(lead['prompt_tags'][0], r'karin \(blue archive\)')
        mapping = self.blind_con.execute('SELECT * FROM blind_bindings WHERE blind_character_id=?',
                                         (blind_id,)).fetchone()
        self.assertEqual(mapping['status'], 'BOUND')
        self.assertEqual(mapping['story_id'], story_id)

    def test_bind_recompile_order_and_export(self):
        import n2a_blind
        profile = self._create()
        blind_id = profile['blind_character_id']
        story_id = create_story(self.con, 'test', 'BLIND', 'text', ['nsfw'])
        add_role(self.con, story_id, 'LEAD', 'blind lead')
        bind_role(self.con, story_id, 'LEAD', blind_id)
        album = self.root / 'sources' / 'test_album'
        album.mkdir(parents=True)
        (album / 'album.json').write_text(json.dumps({'character_id': blind_id}), encoding='utf-8')

        calls = []
        original = n2a_blind._run_album_step

        def fake(album_dir, step, db, extra=None):
            calls.append((step, tuple(extra or ()), str(db)))
            return {'step': step, 'exit': 0, 'output': ''}

        n2a_blind._run_album_step = fake
        try:
            result = bind_blind(self.con, self.blind_con, blind_id, album_dir=album,
                                recompile=True, export=True, db=self.db)
        finally:
            n2a_blind._run_album_step = original
        self.assertEqual([c[0] for c in calls], ['board', 'shots', 'qa', 'seal', 'export'])
        board_extra = calls[0][1]
        self.assertIn('--evidence', board_extra)
        self.assertIn('--user-confirmed', board_extra)
        self.assertTrue(all(c[2] == str(self.db) for c in calls))
        self.assertEqual([s['step'] for s in result['steps']], ['board', 'shots', 'qa', 'seal', 'export'])

    def test_bind_all_by_real_character(self):
        from n2a_blind import bind_all
        blinds = []
        for index in (1, 2):
            profile = self._create()
            blind_id = profile['blind_character_id']
            blinds.append(blind_id)
            story_id = create_story(self.con, f'test {index}', 'BLIND', 'text', ['nsfw'])
            add_role(self.con, story_id, 'LEAD', 'blind lead')
            bind_role(self.con, story_id, 'LEAD', blind_id)
            album = self.root / 'sources' / f'album_{index}'
            album.mkdir(parents=True)
            (album / 'album.json').write_text(json.dumps({'character_id': blind_id}), encoding='utf-8')
            (album / 'pipeline.state.json').write_text(json.dumps({
                'story_id': story_id}), encoding='utf-8')
            (album / 'research_visual.json').write_text(json.dumps({
                'visual_bible': {'characters': {'LEAD': {
                    'character_id': blind_id, 'prompt_tags': ['1girl']}}}}), encoding='utf-8')

        sources = self.root / 'sources'
        dry = bind_all(self.con, self.blind_con, 'c1', db=self.db,
                       dry_run=True, sources_root=sources)
        self.assertEqual(dry['count'], 2)
        self.assertEqual(dry['bound'], 0)
        self.assertEqual(self.con.execute(
            'SELECT count(*) FROM characters WHERE id IN (?,?)', tuple(blinds)).fetchone()[0], 2)

        result = bind_all(self.con, self.blind_con, 'c1', db=self.db, sources_root=sources)
        self.assertEqual(result['count'], 2)
        self.assertEqual(result['bound'], 2)
        for blind_id in blinds:
            self.assertEqual(self.con.execute(
                'SELECT count(*) FROM characters WHERE id=?', (blind_id,)).fetchone()[0], 0)
            self.assertEqual(self.blind_con.execute(
                'SELECT status FROM blind_bindings WHERE blind_character_id=?',
                (blind_id,)).fetchone()['status'], 'BOUND')
        for index in (1, 2):
            album = self.root / 'sources' / f'album_{index}'
            self.assertEqual(json.loads((album / 'album.json').read_text(encoding='utf-8'))['character_id'], 'c1')
            lead = json.loads((album / 'research_visual.json').read_text(encoding='utf-8'))[
                'visual_bible']['characters']['LEAD']
            self.assertEqual(lead['character_id'], 'c1')
            self.assertEqual(lead['prompt_tags'][0], r'karin \(blue archive\)')

    def test_repair_album_resolves_from_casting_and_clears_dead_refs(self):
        from n2a_blind import repair_album
        story_id = create_story(self.con, 'repair me', 'BLIND', 'text', ['nsfw'])
        add_role(self.con, story_id, 'LEAD', 'blind lead')
        bind_role(self.con, story_id, 'LEAD', 'c1')
        album = self.root / 'sources' / 'dead_album'
        album.mkdir(parents=True)
        (album / 'album.json').write_text(json.dumps({
            'mode': 'BLIND', 'role_key': 'LEAD', 'character_id': None}), encoding='utf-8')
        (album / 'pipeline.state.json').write_text(json.dumps({
            'story_id': story_id}), encoding='utf-8')
        (album / 'research_visual.json').write_text(json.dumps({
            'visual_bible': {'characters': {'LEAD': {
                'character_id': None,
                'provenance': 'bound to character:blind:dead123 before delete'}}}
        }), encoding='utf-8')

        preview = repair_album(self.con, album, dry_run=True)
        self.assertTrue(preview['changed_files'])
        self.assertIsNone(json.loads((album / 'album.json').read_text(encoding='utf-8'))['character_id'])

        result = repair_album(self.con, album)
        self.assertEqual(result['real_character_id'], 'c1')
        album_data = json.loads((album / 'album.json').read_text(encoding='utf-8'))
        self.assertEqual(album_data['character_id'], 'c1')
        lead = json.loads((album / 'research_visual.json').read_text(encoding='utf-8'))[
            'visual_bible']['characters']['LEAD']
        self.assertEqual(lead['character_id'], 'c1')
        self.assertIn('c1', lead['provenance'])
        self.assertNotIn('character:blind:dead123', lead['provenance'])

    def test_repair_escapes_invalid_identity_tag(self):
        from n2a_blind import repair_album
        story_id = create_story(self.con, 'tag repair', 'BLIND', 'text', ['nsfw'])
        add_role(self.con, story_id, 'LEAD', 'lead')
        bind_role(self.con, story_id, 'LEAD', 'c1')
        album = self.root / 'sources' / 'tag_album'
        album.mkdir(parents=True)
        (album / 'album.json').write_text(json.dumps({
            'mode': 'BLIND', 'role_key': 'LEAD', 'character_id': 'c1'}), encoding='utf-8')
        (album / 'research_visual.json').write_text(json.dumps({
            'visual_bible': {'characters': {'LEAD': {
                'character_id': 'c1',
                'prompt_tags': ['1girl', 'karin (blue archive)', 'karin (blue archive)']}}}
        }), encoding='utf-8')
        repair_album(self.con, album)
        tags = json.loads((album / 'research_visual.json').read_text(encoding='utf-8'))[
            'visual_bible']['characters']['LEAD']['prompt_tags']
        self.assertEqual(tags, ['1girl', r'karin \(blue archive\)'])

    def test_ensure_plan_snapshot_after_casting_bump(self):
        from n2a_blind import _ensure_plan_snapshot
        story_id = create_story(self.con, 'snapshot', 'BLIND', 'text', ['nsfw'])
        self.con.execute("""INSERT INTO story_revisions(id,story_id,revision,plan_json,source_sha256)
                            VALUES('plan_one',?,1,'{"approval":{"status":"APPROVED"}}','src')""",
                         (story_id,))
        self.con.commit()
        add_role(self.con, story_id, 'LEAD', 'lead')
        bind_role(self.con, story_id, 'LEAD', 'c1')
        self.assertEqual(self.con.execute('SELECT current_revision FROM stories WHERE id=?',
                                          (story_id,)).fetchone()[0], 2)
        self.assertTrue(_ensure_plan_snapshot(self.con, story_id))
        rows = list(self.con.execute('SELECT revision,plan_json,source_sha256 FROM story_revisions '
                                     'WHERE story_id=? ORDER BY revision', (story_id,)))
        self.assertEqual([r[0] for r in rows], [1, 2])
        self.assertEqual(rows[1]['plan_json'], rows[0]['plan_json'])
        self.assertEqual(rows[1]['source_sha256'], 'src')
        self.assertFalse(_ensure_plan_snapshot(self.con, story_id))

    def test_bind_keep_blind_keeps_character(self):
        profile = self._create()
        blind_id = profile['blind_character_id']
        story_id = create_story(self.con, 'keep', 'BLIND', 'text', ['nsfw'])
        add_role(self.con, story_id, 'LEAD', 'lead')
        bind_role(self.con, story_id, 'LEAD', blind_id)
        album = self.root / 'sources' / 'keep_album'
        album.mkdir(parents=True)
        (album / 'album.json').write_text(json.dumps({
            'character_id': blind_id, 'role_key': 'LEAD'}), encoding='utf-8')
        (album / 'pipeline.state.json').write_text(json.dumps({
            'story_id': story_id}), encoding='utf-8')

        result = bind_blind(self.con, self.blind_con, blind_id, album_dir=album,
                            keep_blind=True)
        self.assertTrue(result['kept_blind_character'])
        self.assertFalse(result['deleted_blind_character'])
        self.assertEqual(self.con.execute('SELECT count(*) FROM characters WHERE id=?',
                                          (blind_id,)).fetchone()[0], 1)
        self.assertGreater(self.con.execute('SELECT count(*) FROM character_tags WHERE character_id=?',
                                            (blind_id,)).fetchone()[0], 0)
        self.assertEqual(json.loads((album / 'album.json').read_text(encoding='utf-8'))[
            'character_id'], 'c1')
        active = self.con.execute('''SELECT character_id FROM story_castings
            WHERE story_role_id=(SELECT id FROM story_roles WHERE story_id=? AND role_key='LEAD')
            AND until_revision IS NULL''', (story_id,)).fetchone()
        self.assertEqual(active['character_id'], 'c1')
        self.assertEqual(self.blind_con.execute(
            'SELECT status FROM blind_bindings WHERE blind_character_id=?',
            (blind_id,)).fetchone()['status'], 'BOUND')

    def test_partial_bind_keeps_other_story_blind(self):
        profile = self._create()
        blind_id = profile['blind_character_id']
        stories, albums = [], []
        for index in (1, 2):
            story_id = create_story(self.con, f'shared {index}', 'BLIND', 'text', ['nsfw'])
            add_role(self.con, story_id, 'LEAD', 'lead')
            bind_role(self.con, story_id, 'LEAD', blind_id)
            album = self.root / 'sources' / f'shared_{index}'
            album.mkdir(parents=True)
            (album / 'album.json').write_text(json.dumps({
                'character_id': blind_id, 'role_key': 'LEAD'}), encoding='utf-8')
            (album / 'pipeline.state.json').write_text(json.dumps({
                'story_id': story_id}), encoding='utf-8')
            stories.append(story_id)
            albums.append(album)

        bind_blind(self.con, self.blind_con, blind_id, album_dir=albums[0],
                   keep_blind=True)
        states = []
        for story_id in stories:
            row = self.con.execute('''SELECT character_id FROM story_castings
                WHERE story_role_id=(SELECT id FROM story_roles WHERE story_id=? AND role_key='LEAD')
                AND until_revision IS NULL''', (story_id,)).fetchone()
            states.append(row['character_id'])
        self.assertEqual(states, ['c1', blind_id])
        self.assertEqual(json.loads((albums[1] / 'album.json').read_text(encoding='utf-8'))[
            'character_id'], blind_id)
        self.assertEqual(self.con.execute('SELECT count(*) FROM characters WHERE id=?',
                                          (blind_id,)).fetchone()[0], 1)

    def test_export_auto_approves_stale_stage(self):
        import n2a_blind
        calls = []

        def fake(album_dir, step, db, extra=None):
            calls.append((step, tuple(extra or ())))
            if step == 'status':
                return {'step': step, 'exit': 0, 'output': json.dumps({
                    'status': 'PASS', 'result': {'stages': [
                        {'stage': 'STORY', 'status': 'APPROVED'},
                        {'stage': 'RESEARCH_VISUAL', 'status': 'APPROVED'},
                        {'stage': 'STORYBOARD', 'status': 'APPROVED'},
                        {'stage': 'PROMPTS', 'status': 'STALE'},
                    ]}})}
            return {'step': step, 'exit': 0, 'output': ''}

        original = n2a_blind._run_album_step
        n2a_blind._run_album_step = fake
        try:
            steps = n2a_blind._run_pipeline(self.root, self.db, True, True,
                                            'evidence', approve_stages=True)
        finally:
            n2a_blind._run_album_step = original
        names = [c[0] for c in calls]
        self.assertEqual(names, ['board', 'shots', 'qa', 'seal', 'status',
                                 'submit', 'approve', 'export'])
        self.assertEqual(calls[5][1][:2], ('--stage', 'PROMPTS'))
        self.assertEqual(calls[6][1][:2], ('--stage', 'PROMPTS'))
        self.assertEqual([s['step'] for s in steps][-1], 'export')

    def test_delete_unused_blind(self):
        from n2a_blind import delete_blind
        profile = self._create()
        blind_id = profile["blind_character_id"]
        result = delete_blind(self.con, self.blind_con, blind_id)
        self.assertEqual(result["status"], "DELETED")
        self.assertEqual(self.con.execute("SELECT count(*) FROM characters WHERE id=?",
                                          (blind_id,)).fetchone()[0], 0)
        self.assertEqual(self.con.execute("SELECT count(*) FROM character_tags WHERE character_id=?",
                                          (blind_id,)).fetchone()[0], 0)
        self.assertEqual(self.blind_con.execute(
            "SELECT count(*) FROM blind_bindings WHERE blind_character_id=?",
            (blind_id,)).fetchone()[0], 0)

    def test_delete_bound_blind_redirects_castings(self):
        from n2a_blind import delete_blind
        profile = self._create()
        blind_id = profile["blind_character_id"]
        story_id = create_story(self.con, "delete-bound", "BLIND", "text", ["nsfw"])
        add_role(self.con, story_id, "LEAD", "lead")
        bind_role(self.con, story_id, "LEAD", blind_id)
        bind_blind(self.con, self.blind_con, blind_id, keep_blind=True)
        result = delete_blind(self.con, self.blind_con, blind_id)
        self.assertEqual(result["redirected_to"], "c1")
        self.assertEqual(self.con.execute("SELECT count(*) FROM characters WHERE id=?",
                                          (blind_id,)).fetchone()[0], 0)
        active = self.con.execute("""SELECT character_id FROM story_castings
            WHERE story_role_id=(SELECT id FROM story_roles WHERE story_id=? AND role_key='LEAD')
            AND until_revision IS NULL""", (story_id,)).fetchone()
        self.assertEqual(active["character_id"], "c1")
        self.assertEqual(self.con.execute(
            "SELECT count(*) FROM story_castings WHERE character_id=?", (blind_id,)).fetchone()[0], 0)
        self.assertEqual(self.blind_con.execute(
            "SELECT count(*) FROM blind_bindings WHERE blind_character_id=?",
            (blind_id,)).fetchone()[0], 0)

    def test_partial_bind_does_not_touch_other_album(self):
        profile = self._create()
        blind_id = profile["blind_character_id"]
        stories = []
        albums = []
        for index in (1, 2):
            story_id = create_story(self.con, f"partial {index}", "BLIND", "text", ["nsfw"])
            add_role(self.con, story_id, "LEAD", "lead")
            bind_role(self.con, story_id, "LEAD", blind_id)
            album = self.root / "sources" / f"partial_{index}"
            album.mkdir(parents=True)
            (album / "album.json").write_text(json.dumps({
                "character_id": blind_id, "role_key": "LEAD"}), encoding="utf-8")
            (album / "pipeline.state.json").write_text(json.dumps({
                "story_id": story_id}), encoding="utf-8")
            (album / "research_visual.json").write_text(json.dumps({
                "visual_bible": {"characters": {"LEAD": {
                    "character_id": blind_id, "prompt_tags": ["1girl"]}}}}), encoding="utf-8")
            stories.append(story_id)
            albums.append(album)

        result = bind_blind(self.con, self.blind_con, blind_id,
                            story_id=stories[0], role_key="LEAD",
                            keep_blind=True, sources_root=self.root / "sources")
        self.assertEqual(result["status"], "BOUND")
        self.assertEqual(json.loads((albums[0] / "album.json").read_text(encoding="utf-8"))[
            "character_id"], "c1")
        self.assertEqual(json.loads((albums[1] / "album.json").read_text(encoding="utf-8"))[
            "character_id"], blind_id)
        lead_a = json.loads((albums[0] / "research_visual.json").read_text(encoding="utf-8"))[
            "visual_bible"]["characters"]["LEAD"]
        lead_b = json.loads((albums[1] / "research_visual.json").read_text(encoding="utf-8"))[
            "visual_bible"]["characters"]["LEAD"]
        self.assertEqual(lead_a["character_id"], "c1")
        self.assertEqual(lead_b["character_id"], blind_id)

    def test_bind_with_failed_step_reports_errors(self):
        import n2a_blind
        profile = self._create()
        blind_id = profile["blind_character_id"]
        story_id = create_story(self.con, "failed step", "BLIND", "text", ["nsfw"])
        add_role(self.con, story_id, "LEAD", "lead")
        bind_role(self.con, story_id, "LEAD", blind_id)
        album = self.root / "sources" / "failed_step"
        album.mkdir(parents=True)
        (album / "album.json").write_text(json.dumps({
            "character_id": blind_id, "role_key": "LEAD"}), encoding="utf-8")
        (album / "pipeline.state.json").write_text(json.dumps({
            "story_id": story_id}), encoding="utf-8")

        original = n2a_blind._run_pipeline

        def failing(album_dir, db, recompile, export, evidence, approve_stages=False):
            return [{"step": "board", "exit": 1, "output": "CASTING_MISMATCH: LEAD"}]

        n2a_blind._run_pipeline = failing
        try:
            result = bind_blind(self.con, self.blind_con, blind_id,
                                album_dir=album, recompile=True, keep_blind=True)
        finally:
            n2a_blind._run_pipeline = original
        self.assertEqual(result["status"], "BOUND_WITH_ERRORS")
        self.assertEqual(result["failed_steps"][0]["step"], "board")

    def test_pipeline_stops_on_failure(self):
        import n2a_blind
        calls = []
        original = n2a_blind._run_album_step

        def failing(album_dir, step, db, extra=None):
            calls.append(step)
            return {'step': step, 'exit': 1, 'output': 'boom'}

        n2a_blind._run_album_step = failing
        try:
            steps = n2a_blind._run_pipeline(self.root, self.db, True, True, 'evidence')
        finally:
            n2a_blind._run_album_step = original
        self.assertEqual(calls, ['board'])
        self.assertEqual([s['step'] for s in steps], ['board'])


if __name__ == '__main__':
    unittest.main()