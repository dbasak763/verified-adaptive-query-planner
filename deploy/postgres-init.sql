CREATE TABLE IF NOT EXISTS evaluations (
    run_id TEXT NOT NULL,
    model_family TEXT NOT NULL,
    benchmark TEXT NOT NULL,
    faithfulness_score DOUBLE PRECISION NOT NULL,
    groundedness_score DOUBLE PRECISION NOT NULL,
    token_cost_usd DOUBLE PRECISION NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL
);

INSERT INTO evaluations VALUES
    ('eval-101', 'router-small', 'faq-rag', 0.91, 0.88, 0.014, '2026-07-18T10:00:00Z'),
    ('eval-102', 'router-small', 'policy-rag', 0.86, 0.83, 0.012, '2026-07-18T10:01:00Z'),
    ('eval-201', 'router-medium', 'faq-rag', 0.95, 0.93, 0.027, '2026-07-18T10:00:00Z'),
    ('eval-202', 'router-medium', 'policy-rag', 0.92, 0.90, 0.025, '2026-07-18T10:01:00Z');

REVOKE ALL ON evaluations FROM PUBLIC;
GRANT SELECT ON evaluations TO vaqp;
