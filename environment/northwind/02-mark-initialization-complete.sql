BEGIN;
CREATE SCHEMA portfolio_control;
CREATE TABLE portfolio_control.initialization (
    initialized boolean PRIMARY KEY CHECK (initialized)
);
INSERT INTO portfolio_control.initialization (initialized) VALUES (true);
COMMIT;
