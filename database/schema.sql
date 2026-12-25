CREATE TABLE IF NOT EXISTS user_policy (
  username VARCHAR(50) NOT NULL,
  sensitivity_grade VARCHAR(20) NOT NULL DEFAULT 'moderate', threshold
 DECIMAL(6,4) NOT NULL DEFAULT 0.7000, enforcement_enabled TINYINT(1) NOT NULL DEFAULT 1,
  policy_version INT NOT NULL DEFAULT 1,
  updated_by VARCHAR(50) NOT NULL DEFAULT 'system',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (username),
  INDEX idx_policy_grade (sensitivity_grade)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS penalty_episodes (
  id BIGINT NOT NULL AUTO_INCREMENT,
  username VARCHAR(50) NOT NULL,
  ip_address VARCHAR(45) NOT NULL,
  started_at DATETIME(3) NOT NULL,
  last_detection_at DATETIME(3) NOT NULL,
  reset_due_at DATETIME(3) NOT NULL,
  ended_at DATETIME(3) DEFAULT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  current_penalty_type VARCHAR(20) NOT NULL,
  current_limit VARCHAR(30) NOT NULL,
  sensitivity_grade VARCHAR(20) NOT NULL,
  current_queue_id VARCHAR(64) DEFAULT NULL,
  current_event_id BIGINT DEFAULT NULL,
  event_count INT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  INDEX idx_episode_user (username),
  INDEX idx_episode_ip_status (ip_address, status),
  INDEX idx_episode_due (status, reset_due_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS penalty_logs (
  id BIGINT NOT NULL AUTO_INCREMENT,
  episode_id BIGINT NOT NULL,
  username VARCHAR(50) NOT NULL,
  ip_address VARCHAR(45) NOT NULL,
  penalty_type VARCHAR(20) NOT NULL, bandwidth_before VARCHAR(30) NOT NULL, bandwidth_after VARCHAR(30) NOT NULL,
  applied_at DATETIME(3) NOT NULL,
  reset_at DATETIME(3) DEFAULT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  queue_id VARCHAR(64) DEFAULT NULL,
  confidence DECIMAL(8,6) DEFAULT NULL,
  classification_path VARCHAR(20) DEFAULT NULL,
  sensitivity_grade VARCHAR(20) NOT NULL DEFAULT 'moderate', threshold_used DECIMAL(6,4) DEFAULT NULL,
  policy_version INT NOT NULL DEFAULT 1,
  PRIMARY KEY (id),
  INDEX idx_penalty_episode (episode_id),
  INDEX idx_username (username),
  INDEX idx_penalty_type (penalty_type),
  INDEX idx_applied_at (applied_at),
  INDEX idx_status_applied (status, applied_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

 CREATE TABLE IF NOT EXISTS bandwidth_logs (
  id BIGINT NOT NULL AUTO_INCREMENT,
  username VARCHAR(50) NOT NULL,
  ip_address VARCHAR(45) NOT NULL,
old_bandwidth
 VARCHAR(30) NOT NULL,
new_bandwidth
 VARCHAR(30) NOT NULL,
  change_type VARCHAR(20) NOT NULL,
  reason VARCHAR(512) DEFAULT NULL,
  change_time DATETIME(3) NOT NULL,
  penalty_event_id BIGINT DEFAULT NULL,
  penalty_episode_id BIGINT DEFAULT NULL,
  PRIMARY KEY (id),
  INDEX idx_username (username),
  INDEX idx_change_time (change_time),
INDEX idx_bandwidth_episode (penalty_episode_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_access (
  id BIGINT NOT NULL AUTO_INCREMENT,
  username VARCHAR(50) NOT NULL,
  ip_address VARCHAR(45) NOT NULL,
  mac_address VARCHAR(20) DEFAULT NULL,
  domain VARCHAR(255) NOT NULL,
  traffic_kind VARCHAR(16) DEFAULT 'unknown',
  access_time DATETIME(3) NOT NULL,
  predicted_classification VARCHAR(20) NOT NULL,

  classification VARCHAR(20) NOT NULL,
  confidence DECIMAL(8,6) DEFAULT NULL,
  classification_path VARCHAR(20) DEFAULT NULL,
  sensitivity_grade VARCHAR(20) NOT NULL DEFAULT 'moderate', threshold_used DECIMAL(6,4) DEFAULT NULL,
  policy_version INT NOT NULL DEFAULT 1, enforcement_decision VARCHAR(40) NOT NULL DEFAULT 'none',
  status VARCHAR(20) NOT NULL DEFAULT 'processed', bandwidth_before VARCHAR(30) DEFAULT NULL, bandwidth_after VARCHAR(30) DEFAULT NULL,
  penalty_applied TINYINT(1) NOT NULL DEFAULT 0,
  penalty_type VARCHAR(20) DEFAULT NULL,
  penalty_value VARCHAR(30) DEFAULT NULL,
  penalty_event_id BIGINT DEFAULT NULL,
  penalty_episode_id BIGINT DEFAULT NULL,
  PRIMARY KEY (id),
  INDEX idx_username (username),
  INDEX idx_classification (classification),
  INDEX idx_access_time (access_time),
  INDEX idx_domain (domain(100)),
  INDEX idx_access_episode (penalty_episode_id),
  INDEX idx_sensitivity_grade (sensitivity_grade)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci; 
CREATE TABLE IF NOT EXISTS accounts(username VARCHAR(50) PRIMARY KEY, role_name VARCHAR(16) NOT NULL, password_hash VARCHAR(255) NOT NULL, ip_address VARCHAR(45) UNIQUE) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS policy_audit(id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, username VARCHAR(50), actor VARCHAR(50), old_grade VARCHAR(20), new_grade VARCHAR(20), version_no INT, changed_at DATETIME(3)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS actions(id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, username VARCHAR(50), ip_address VARCHAR(45), target_rate INT, event_id BIGINT, episode_id BIGINT, kind VARCHAR(16), state VARCHAR(16), error_text VARCHAR(200), created_at DATETIME(3)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS environment_guard(id INT PRIMARY KEY, mode_name VARCHAR(16)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS login_guard(username VARCHAR(50) PRIMARY KEY, failures INT DEFAULT 0, locked_until DOUBLE DEFAULT 0) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
