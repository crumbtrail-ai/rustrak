-- Pinned issues stay on top of a project's list.
ALTER TABLE issues ADD COLUMN pinned BOOLEAN NOT NULL DEFAULT FALSE;
CREATE INDEX idx_issues_pinned ON issues(project_id) WHERE pinned;
