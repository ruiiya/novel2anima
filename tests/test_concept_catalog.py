import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'database/src'))

import concept_imports  # noqa: E402
from anima_prompt_parse import (  # noqa: E402
    normalize_term, parse_prompt, split_segments,
)
from n2m_db import apply_migrations, connect  # noqa: E402

LEXICON = ROOT / 'tests/fixtures/concept_lexicon_min.json'


def corpus_record(image_id, prompt, negative=''):
    return {'id': image_id, 'baseModel': 'Anima', 'nsfwLevel': 'X',
            'width': 832, 'height': 1216,
            'meta': {'prompt': prompt, 'negativePrompt': negative, 'sampler': 'er_sde',
                     'steps': 20, 'cfgScale': 5,
                     'civitaiResources': [{'type': 'checkpoint', 'modelVersionId': 1}]}}


class ParserTests(unittest.TestCase):
    def test_split_respects_parentheses(self):
        text = '1girl, (including genitals (chest:1.2), nude), solo, from above'
        self.assertEqual(split_segments(text),
                         ['1girl', '(including genitals (chest:1.2), nude)', 'solo', 'from above'])

    def test_normalize_keeps_score_tag(self):
        self.assertEqual(normalize_term('score_9'), 'score_9')
        self.assertEqual(normalize_term('long_hair'), 'long hair')
        self.assertEqual(normalize_term('(tag:1.2)'), 'tag')

    def test_parse_separates_meta_lora_and_sentences(self):
        parsed = parse_prompt(
            'score_9, masterpiece, 1girl, <lora:style:0.8>, @artist, long hair, '
            'She is standing in the rain while he watches her from behind.')
        self.assertIn('score_9', [m['term'] for m in parsed['meta_tags']])
        self.assertEqual(parsed['loras'][0]['name'], 'style')
        self.assertEqual(len(parsed['sentences']), 1)
        self.assertIn('long hair', parsed['tag_terms'])


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.corpus = base / 'corpus'
        target = self.corpus / 'model-1' / 'version-2'
        target.mkdir(parents=True)
        rows = [
            corpus_record(1, 'score_9, masterpiece, 1girl, 1boy, paizuri, penis, breasts, nude'),
            corpus_record(2, 'sex, 1girl, 1boy, nude. He thrusts into her from behind while she moans.'),
            corpus_record(3, 'cum in pussy, creampie, 1girl, 1boy, sex, penis, cum'),
            corpus_record(4, 'cum drip, nude, long hair, smile'),
            corpus_record(6, 'titfuck, 1girl, 1boy'),
            corpus_record(5, ''),
        ]
        (target / 'images.jsonl').write_text(
            '\n'.join(json.dumps(row) for row in rows) + '\n', encoding='utf-8')
        self.con = connect(base / 'catalog.db')
        apply_migrations(self.con)
        concept_imports.ensure_sources(self.con)
        self.con.execute('''INSERT INTO catalog_tag_relations(namespace,antecedent,consequent,
            relation_type,status) VALUES('danbooru','titfuck','paizuri','ALIAS','active')''')
        self.con.commit()
        concept_imports.import_lexicon(self.con, LEXICON)

    def tearDown(self):
        self.con.close()

    def test_import_corpus_skips_missing_prompt(self):
        result = concept_imports.import_corpus(self.con, self.corpus)
        self.assertEqual(result['imported'], 5)
        self.assertEqual(result['skipped'], 1)
        self.assertEqual(result['corpus_total'], 5)

    def test_derive_evidence_patterns_and_candidates(self):
        concept_imports.import_corpus(self.con, self.corpus)
        concept_imports.derive(self.con, min_support=1, max_prompts=20)
        rows = self.con.execute('''SELECT c.key, e.source, e.term_kind FROM concept_evidence e
                                   JOIN concepts c ON c.id = e.concept_id''').fetchall()
        found = {(row[0], row[1]) for row in rows}
        self.assertIn(('paizuri', 'tag'), found)
        self.assertIn(('paizuri', 'ALIAS'),
                      {(row[0], row[2]) for row in rows})
        self.assertIn(('sex_from_behind', 'pattern'), found)
        self.assertIn(('creampie', 'tag'), found)
        candidates = {row[0] for row in self.con.execute(
            'SELECT term FROM concept_candidates')}
        self.assertIn('cum drip', candidates)
        self.assertNotIn('score_9', candidates)
        self.assertNotIn('masterpiece', candidates)
        self.assertNotIn('long hair', candidates)
        self.assertEqual(
            self.con.execute("SELECT mutex_group FROM concepts WHERE key='nude'").fetchone()[0],
            'coverage')
        self.assertGreater(
            self.con.execute("SELECT count(*) FROM concept_rules").fetchone()[0], 0)

    def test_lexicon_import_is_idempotent(self):
        first = self.con.execute('SELECT count(*) FROM concepts').fetchone()[0]
        concept_imports.import_lexicon(self.con, LEXICON)
        second = self.con.execute('SELECT count(*) FROM concepts').fetchone()[0]
        self.assertEqual(first, second)


if __name__ == '__main__':
    unittest.main()
