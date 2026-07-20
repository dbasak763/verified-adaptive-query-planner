CREATE TABLE IF NOT EXISTS telemetry (
    device_id TEXT NOT NULL,
    region TEXT NOT NULL,
    signal_quality DOUBLE PRECISION NOT NULL,
    latency_ms DOUBLE PRECISION NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
);

INSERT INTO telemetry VALUES
    ('device-101', 'west', 61.0, 48.0, '2026-07-18T10:00:00Z'),
    ('device-102', 'west', 57.0, 54.0, '2026-07-18T10:01:00Z'),
    ('device-201', 'east', 88.0, 21.0, '2026-07-18T10:00:00Z'),
    ('device-202', 'east', 84.0, 24.0, '2026-07-18T10:01:00Z');

REVOKE ALL ON telemetry FROM PUBLIC;
GRANT SELECT ON telemetry TO vaqp;
