CREATE INDEX IF NOT EXISTS ix_continuity_snapshots_shot ON continuity_snapshots(shot_id);
CREATE INDEX IF NOT EXISTS ix_qa_reports_subject ON qa_reports(subject_kind, subject_id);