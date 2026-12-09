-- 012_concept_catalog.sql
-- Catalog concept khai thác từ prompt Civitai/Anima (metadata-only) + rules điều kiện.
-- Không liên quan render; không lưu ảnh.

INSERT OR IGNORE INTO source_registry(id,name,kind,homepage_url,license_label,license_url,usage_notes)
VALUES('civitai','Civitai user-generated image prompts','api','https://civitai.com',
       'Civitai terms + uploader rights; prompts are user content, images not stored',
       'https://civitai.com/content/licenses',
       'Metadata-only: prompt/params/model refs. No image download. Do not bypass access controls.');

CREATE TABLE concept_categories (
  code TEXT PRIMARY KEY,
  label_en TEXT NOT NULL,
  label_vi TEXT,
  description TEXT,
  sort_order INTEGER NOT NULL DEFAULT 0
);

INSERT INTO concept_categories(code,label_en,label_vi,sort_order) VALUES
  ('POSE','Pose','Tư thế',10),
  ('ACTION','Action','Hành động',20),
  ('HAND_ACTION','Hand action','Hành động tay',30),
  ('EXPRESSION','Expression','Biểu cảm',40),
  ('GAZE','Gaze','Ánh nhìn',50),
  ('FOREPLAY','Foreplay','Màn dạo đầu',60),
  ('SEX_ACT','Sex act','Hành vi tình dục',70),
  ('SOLO_SEXUAL','Solo sexual','Tự thỏa mãn',80),
  ('BODY_STATE','Body state','Trạng thái cơ thể',90),
  ('CLOTHING_STATE','Clothing state','Trạng thái trang phục',100),
  ('FLUID','Fluid','Dịch cơ thể',110),
  ('TOY','Toy','Đồ chơi',120),
  ('RESTRAINT','Restraint','Trói buộc',130),
  ('CAMERA','Camera','Máy ảnh',140),
  ('LOCATION','Location','Địa điểm',150);

CREATE TABLE concepts (
  id TEXT PRIMARY KEY,
  key TEXT NOT NULL UNIQUE,
  category TEXT NOT NULL REFERENCES concept_categories(code),
  label_en TEXT NOT NULL,
  label_vi TEXT,
  description_en TEXT,
  nsfw_level TEXT NOT NULL DEFAULT 'unknown'
    CHECK(nsfw_level IN ('safe','sensitive','nsfw','explicit','unknown')),
  actor_min INTEGER NOT NULL DEFAULT 0 CHECK(actor_min >= 0),
  actor_max INTEGER CHECK(actor_max IS NULL OR actor_max >= actor_min),
  requires_penis INTEGER NOT NULL DEFAULT 0 CHECK(requires_penis IN (0,1)),
  mutex_group TEXT,
  review TEXT NOT NULL DEFAULT 'UNVERIFIED' CHECK(review IN ('UNVERIFIED','REVIEWED','VERIFIED')),
  source_record_id TEXT REFERENCES source_records(id),
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_concepts_category ON concepts(category);

CREATE TABLE concept_terms (
  concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
  term TEXT NOT NULL,
  term_kind TEXT NOT NULL DEFAULT 'CANONICAL'
    CHECK(term_kind IN ('CANONICAL','ALIAS','TRIGGER','NEGATIVE')),
  weight_hint REAL,
  note TEXT,
  PRIMARY KEY(concept_id, term, term_kind)
);
CREATE INDEX idx_concept_terms_term ON concept_terms(term);

CREATE TABLE concept_patterns (
  id TEXT PRIMARY KEY,
  concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
  pattern TEXT NOT NULL,
  regex_flags TEXT NOT NULL DEFAULT 'i',
  note TEXT,
  UNIQUE(concept_id, pattern)
);

CREATE TABLE concept_rules (
  id TEXT PRIMARY KEY,
  concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
  relation TEXT NOT NULL
    CHECK(relation IN ('REQUIRES','REQUIRES_ANY','CONFLICTS','IMPLIES','SUGGESTS','ENABLES')),
  target_kind TEXT NOT NULL CHECK(target_kind IN ('TAG','CONCEPT')),
  target_ref TEXT NOT NULL,
  severity TEXT NOT NULL DEFAULT 'WARN' CHECK(severity IN ('ERROR','WARN','INFO')),
  note TEXT,
  review TEXT NOT NULL DEFAULT 'SUGGESTED' CHECK(review IN ('SUGGESTED','REVIEWED','VERIFIED')),
  source_record_id TEXT REFERENCES source_records(id),
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(concept_id, relation, target_kind, target_ref)
);
CREATE INDEX idx_concept_rules_concept ON concept_rules(concept_id);

CREATE TABLE prompt_corpus (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES source_registry(id),
  external_id TEXT NOT NULL,
  model_id INTEGER,
  model_version_id INTEGER,
  base_model TEXT,
  author TEXT,
  nsfw_level TEXT,
  width INTEGER,
  height INTEGER,
  prompt TEXT NOT NULL,
  negative_prompt TEXT,
  params_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(params_json)),
  meta_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(meta_json)),
  prompt_sha256 TEXT NOT NULL,
  retrieved_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(source_id, external_id)
);
CREATE INDEX idx_prompt_corpus_sha ON prompt_corpus(prompt_sha256);
CREATE INDEX idx_prompt_corpus_version ON prompt_corpus(model_version_id);

CREATE TABLE concept_evidence (
  id TEXT PRIMARY KEY,
  concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
  corpus_id TEXT NOT NULL REFERENCES prompt_corpus(id) ON DELETE CASCADE,
  matched_term TEXT NOT NULL,
  term_kind TEXT NOT NULL,
  source TEXT NOT NULL CHECK(source IN ('tag','natural','pattern')),
  position INTEGER,
  weight REAL,
  context_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(context_json)),
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(concept_id, corpus_id, matched_term, source)
);
CREATE INDEX idx_concept_evidence_corpus ON concept_evidence(corpus_id);
CREATE INDEX idx_concept_evidence_concept ON concept_evidence(concept_id);

CREATE TABLE concept_cooccurrence (
  concept_a TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
  concept_b TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
  both_count INTEGER NOT NULL,
  a_count INTEGER NOT NULL,
  b_count INTEGER NOT NULL,
  lift REAL NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY(concept_a, concept_b),
  CHECK(concept_a < concept_b)
);

CREATE TABLE concept_candidates (
  id TEXT PRIMARY KEY,
  term TEXT NOT NULL,
  normalized_term TEXT NOT NULL,
  source_kind TEXT NOT NULL CHECK(source_kind IN ('TAG','NL_PHRASE')),
  category_guess TEXT REFERENCES concept_categories(code),
  support_count INTEGER NOT NULL DEFAULT 0,
  example_corpus_id TEXT REFERENCES prompt_corpus(id),
  status TEXT NOT NULL DEFAULT 'SUGGESTED'
    CHECK(status IN ('SUGGESTED','PROMOTED','REJECTED')),
  note TEXT,
  first_seen_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(normalized_term, source_kind)
);
CREATE INDEX idx_concept_candidates_support ON concept_candidates(support_count DESC);

CREATE TABLE concept_rule_stats (
  rule_id TEXT PRIMARY KEY REFERENCES concept_rules(id) ON DELETE CASCADE,
  checked_count INTEGER NOT NULL DEFAULT 0,
  satisfied_count INTEGER NOT NULL DEFAULT 0,
  violated_count INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE VIEW v_concept_author_support AS
SELECT e.concept_id, p.author, count(DISTINCT p.prompt_sha256) AS prompt_support
FROM concept_evidence e
JOIN prompt_corpus p ON p.id = e.corpus_id
WHERE p.author IS NOT NULL AND p.author <> ''
GROUP BY e.concept_id, p.author;

CREATE VIEW v_concept_support AS
SELECT e.concept_id, c.key, c.category, c.review,
       count(DISTINCT p.prompt_sha256) AS prompt_support,
       sum(CASE WHEN e.source = 'natural' THEN 1 ELSE 0 END) AS natural_hits,
       sum(CASE WHEN e.source = 'pattern' THEN 1 ELSE 0 END) AS pattern_hits
FROM concept_evidence e
JOIN concepts c ON c.id = e.concept_id
JOIN prompt_corpus p ON p.id = e.corpus_id
GROUP BY e.concept_id;
