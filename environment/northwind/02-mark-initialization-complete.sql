-- This marker gives the health check and fixture a shared signal that initialization reached its final step.
BEGIN;
CREATE SCHEMA portfolio_control;
CREATE TABLE portfolio_control.initialization (
    initialized boolean PRIMARY KEY CHECK (initialized)
);
INSERT INTO portfolio_control.initialization (initialized) VALUES (true);
COMMIT;
