-- What the API and the worker may do. Runs as the owner after every migration, so a new
-- table is covered too. It runs as one transaction: a working app never sees a half-way state.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM secondknock_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO secondknock_app;

-- The past is written once. The table's trigger says the same; this is the second lock.
REVOKE UPDATE, DELETE ON timeline_events FROM secondknock_app;
REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM secondknock_app;
