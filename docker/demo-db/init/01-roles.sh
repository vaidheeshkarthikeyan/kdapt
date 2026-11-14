#!/bin/sh
# Runs once, when the demo-db volume is first initialised (postgres image
# entrypoint). Creates the read role wren-ui uses as its data source login.
#   demo_owner  (POSTGRES_USER)  owns kdapt_demo; the generators write as it.
#   demo_reader                   SELECT on every demo schema the owner
#                                 creates (default privileges), plus write on
#                                 kdapt_plan, granted by the wholesale
#                                 generator for the supply planner.
# Re-runnable on a remote server: psql -v reader_password=... -f docker/demo-db/roles.sql
set -e
psql -v ON_ERROR_STOP=1 \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v reader_password="$DEMO_READER_PASSWORD" \
     -f /demo-db/roles.sql
