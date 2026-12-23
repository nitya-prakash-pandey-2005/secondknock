-- Makes the database. restore.sh runs this file too, with another name.
\if :{?database}
\else
  \set database secondknock
\endif
CREATE DATABASE :"database" OWNER secondknock_owner;
REVOKE ALL ON DATABASE :"database" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"database" TO secondknock_app;
