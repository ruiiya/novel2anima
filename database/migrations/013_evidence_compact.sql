-- 013_evidence_compact.sql
-- concept_evidence là derived cache: bỏ id/context/created_at, dùng PK tự nhiên + WITHOUT ROWID.
-- Giữ nguyên dữ liệu hiện có bằng cách copy sang bảng compact rồi thay thế.

DROP VIEW IF EXISTS v_concept_support;
DROP VIEW IF EXISTS v_concept_author_support;

CREATE TABLE concept_evidence_compact (
  concept_id TEXT NOT NULL,
  corpus_id TEXT NOT NULL,
  matched_term TEXT NOT NULL,
  term_kind TEXT NOT NULL,
  source TEXT NOT NULL,
  position INTEGER,
  weight REAL,
  PRIMARY KEY (concept_id, corpus_id, matched_term, source)
) WITHOUT ROWID;

INSERT OR IGNORE INTO concept_evidence_compact
  (concept_id, corpus_id, matched_term, term_kind, source, position, weight)
SELECT concept_id, corpus_id, matched_term, term_kind, source, position, weight
FROM concept_evidence;

DROP TABLE concept_evidence;
ALTER TABLE concept_evidence_compact RENAME TO concept_evidence;

CREATE INDEX idx_concept_evidence_corpus ON concept_evidence(corpus_id);

CREATE VIEW v_concept_support AS
SELECT e.concept_id, c.key, c.category, c.review,
       count(DISTINCT p.prompt_sha256) AS prompt_support,
       sum(CASE WHEN e.source = 'natural' THEN 1 ELSE 0 END) AS natural_hits,
       sum(CASE WHEN e.source = 'pattern' THEN 1 ELSE 0 END) AS pattern_hits
FROM concept_evidence e
JOIN concepts c ON c.id = e.concept_id
JOIN prompt_corpus p ON p.id = e.corpus_id
GROUP BY e.concept_id;

CREATE VIEW v_concept_author_support AS
SELECT e.concept_id, p.author, count(DISTINCT p.prompt_sha256) AS prompt_support
FROM concept_evidence e
JOIN prompt_corpus p ON p.id = e.corpus_id
WHERE p.author IS NOT NULL AND p.author <> ''
GROUP BY e.concept_id, p.author;
