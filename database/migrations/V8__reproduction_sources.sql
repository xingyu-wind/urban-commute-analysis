-- Dedicated multi-metric contract; historical 0-10 observations remain unchanged.
CREATE TABLE reproduction_dataset (
 id VARCHAR(96) PRIMARY KEY,
 metadata JSON NOT NULL,
 input_sha256 CHAR(64) NOT NULL,
 quality JSON NOT NULL,
 imported_at DATETIME(3) NOT NULL DEFAULT (UTC_TIMESTAMP(3))
) ENGINE=InnoDB;
CREATE TABLE reproduction_entity (
 dataset_id VARCHAR(96) NOT NULL,
 id VARCHAR(160) NOT NULL,
 kind VARCHAR(16) NOT NULL,
 metadata JSON NOT NULL,
 PRIMARY KEY(dataset_id,id,kind),
 FOREIGN KEY(dataset_id) REFERENCES reproduction_dataset(id)
) ENGINE=InnoDB;
CREATE TABLE reproduction_observation (
 id CHAR(64) PRIMARY KEY,
 dataset_id VARCHAR(96) NOT NULL,
 target_type VARCHAR(16) NOT NULL,
 target_id VARCHAR(160) NOT NULL,
 local_date DATE NOT NULL,
 observed_at VARCHAR(48) NULL,
 sample_count INT NOT NULL,
 payload JSON NOT NULL,
 withdrawn BOOLEAN NOT NULL DEFAULT FALSE,
 FOREIGN KEY(dataset_id) REFERENCES reproduction_dataset(id),
 INDEX reproduction_window(dataset_id,local_date,target_type),
 CHECK(sample_count > 0)
) ENGINE=InnoDB;
CREATE TABLE reproduction_revision (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 observation_id CHAR(64) NOT NULL,
 actor VARCHAR(64) NOT NULL,
 reason VARCHAR(256) NOT NULL,
 withdrawn BOOLEAN NOT NULL,
 created_at DATETIME(3) NOT NULL DEFAULT (UTC_TIMESTAMP(3)),
 FOREIGN KEY(observation_id) REFERENCES reproduction_observation(id)
) ENGINE=InnoDB;
CREATE TABLE reproduction_task (
 id CHAR(36) PRIMARY KEY,
 dataset_id VARCHAR(96) NOT NULL,
 status VARCHAR(16) NOT NULL,
 active_scope VARCHAR(96) UNIQUE,
 actor VARCHAR(64) NOT NULL,
 input_sha256 CHAR(64) NOT NULL,
 input JSON NOT NULL,
 result JSON NULL,
 error_code VARCHAR(48) NULL,
 attempts INT NOT NULL DEFAULT 1,
 created_at DATETIME(3) NOT NULL DEFAULT (UTC_TIMESTAMP(3)),
 updated_at DATETIME(3) NOT NULL DEFAULT (UTC_TIMESTAMP(3)),
 FOREIGN KEY(dataset_id) REFERENCES reproduction_dataset(id),
 CHECK(status IN ('WAITING','RUNNING','SUCCEEDED','FAILED'))
) ENGINE=InnoDB;
ALTER TABLE app_user ADD COLUMN display_name VARCHAR(80) NOT NULL DEFAULT '',
 ADD COLUMN avatar VARCHAR(32) NOT NULL DEFAULT 'blue';
