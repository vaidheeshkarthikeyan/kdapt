"""Shared helpers for the KDAPT industry demo datasets (database kdapt_demo).

  env         load docker/.env and the repo-root .env into os.environ
  db          connect to the demo database, bulk-load DataFrames, reset schemas
  timeseries  week helpers, seasonality curves, demand sampling, US calendar
  wren        authenticated wren-ui GraphQL client: data source, ModelSet,
              tables, relationships, deploy, knowledge seeding, question checks
"""
