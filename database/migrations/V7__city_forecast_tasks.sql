-- Persistent orchestration; scientific publication remains in the V5 tables.
CREATE TABLE city_forecast_task (
 id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
 city_id VARCHAR(64) NOT NULL,
 dataset_id VARCHAR(64) NOT NULL,
 request_sha256 CHAR(64) NOT NULL UNIQUE,
 active_scope CHAR(64) NULL UNIQUE,
 status VARCHAR(16) NOT NULL,
 operated_by VARCHAR(64) NOT NULL,
 import_ids JSON NOT NULL,
 result JSON NULL,
 error_code VARCHAR(48) NULL,
 created_at DATETIME(3) NOT NULL DEFAULT (UTC_TIMESTAMP(3)),
 updated_at DATETIME(3) NOT NULL DEFAULT (UTC_TIMESTAMP(3)),
 FOREIGN KEY (city_id) REFERENCES city(id),
 FOREIGN KEY (dataset_id) REFERENCES dataset_registry(dataset_id),
 CHECK (status IN ('WAITING','RUNNING','SUCCEEDED','FAILED')),
 CHECK ((status IN ('WAITING','RUNNING') AND active_scope IS NOT NULL) OR
        (status IN ('SUCCEEDED','FAILED') AND active_scope IS NULL))
) ENGINE=InnoDB;
