#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../core"
export SUPER35_PRODUCTION=1
export SUPER35_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
sandbox=$(mktemp -d)
trap 'rm -rf -- "$sandbox"' EXIT
export SUPER35_DATABASE="$sandbox/test.sqlite3" SUPER35_MEDIA="$sandbox/media"
python -m pip check
python manage.py check --deploy --fail-level WARNING
python manage.py makemigrations --dry-run --check
python manage.py migrate --noinput
python manage.py migrate --check
python manage.py collectstatic --noinput --verbosity 0
python manage.py check_portfolio
unset SUPER35_PRODUCTION
export DJANGO_SECRET_KEY="$SUPER35_SECRET_KEY"
python manage.py test --noinput
