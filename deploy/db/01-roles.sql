-- Runs once, when the database volume is new. Two roles:
--   secondknock_owner  owns the tables and runs migrations
--   secondknock_app    is used by the API and the worker (see grants.sql)
-- \getenv reads the passwords from the container, so they are on no command line.
\getenv owner_password DB_OWNER_PASSWORD
\getenv app_password DB_APP_PASSWORD
CREATE ROLE secondknock_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE secondknock_app LOGIN PASSWORD :'app_password';
-- The built-in superuser can then only be used from inside the database container.
ALTER ROLE postgres PASSWORD NULL;
