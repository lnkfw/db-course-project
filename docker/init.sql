-- Migration 0002 owns the role and grants. Apply the configured password after migration.
\getenv app_password APP_PASSWORD
ALTER ROLE ads_app LOGIN PASSWORD :'app_password';
