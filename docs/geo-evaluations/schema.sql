-- MAIN ONLY: additive PostgreSQL schema, no changes to scan tables or worker.
BEGIN;
CREATE TABLE IF NOT EXISTS geo_evaluations (
  id VARCHAR(36) PRIMARY KEY,
  account_id INTEGER NOT NULL,
  fingerprint VARCHAR(64) NOT NULL,
  dataset JSON NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_geo_evaluations_dataset UNIQUE(account_id, fingerprint)
);
CREATE INDEX IF NOT EXISTS ix_geo_evaluations_account_id ON geo_evaluations(account_id);
CREATE TABLE IF NOT EXISTS geo_evaluation_batches (
  account_id INTEGER NOT NULL,
  fingerprint VARCHAR(64) NOT NULL,
  report_id VARCHAR(36) NOT NULL,
  PRIMARY KEY(account_id, fingerprint)
);
CREATE INDEX IF NOT EXISTS ix_geo_evaluation_batches_report_id ON geo_evaluation_batches(report_id);
COMMIT;
-- Rollback app release first; retain these tables and imported datasets.
