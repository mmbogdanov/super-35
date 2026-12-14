#!/usr/bin/env bash
# Install as a root-owned file on the VPS. Never execute repository scripts as root.
set -Eeuo pipefail
umask 022
read -r sha
[[ $sha =~ ^[0-9a-f]{40}$ ]] || exit 2
exec 9>/run/lock/super35-release.lock
flock -w 300 9
base=/opt/super-35
db=/var/lib/super-35/db.sqlite3
media=/home/django/super-35/website/media
repo=https://github.com/mmbogdanov/super-35.git
old=$(readlink -e "$base/current")
release=$(mktemp -d "$base/releases/$sha.XXXXXXXX")
chmod 755 "$release"
install -d -o django -g django "$release/src" "$release/venv"
app() { runuser -u django -- "$@"; }
app git clone -q --single-branch --depth 1 -b main "$repo" "$release/src"
[[ $(app git -C "$release/src" rev-parse HEAD) == "$sha" ]] || {
    echo 'Superseded by a newer commit'; exit 1;
}
cd "$release/src/core"
app /opt/python-jammy/3.12.16/bin/python3.12 -m venv "$release/venv"
python="$release/venv/bin/python"
app "$python" -m pip install -q --disable-pip-version-check -r ../requirements.txt
app "$python" -m pip check
export SUPER35_PRODUCTION=1 SUPER35_MEDIA="$media"
export SUPER35_SECRET_KEY="$(openssl rand -hex 48)"
export SUPER35_DATABASE="$release/src/check.sqlite3"
manage() { app "$python" manage.py "$@"; }
snapshot() {
    app /usr/bin/python3 -I - "$db" "$1" <<'PY'
import sqlite3, sys
with sqlite3.connect("file:" + sys.argv[1] + "?mode=ro", uri=True) as src:
    with sqlite3.connect(sys.argv[2]) as dest:
        src.backup(dest)
PY
}
umask 077
snapshot "$SUPER35_DATABASE"
umask 022
manage check --deploy --fail-level WARNING
manage migrate --noinput
manage collectstatic --noinput --verbosity 0
ln -s "$release/src/core/collected_static" "$release/static"
manage optimize_images
manage check_portfolio
app rm -- "$SUPER35_DATABASE"
[[ $(app git ls-remote "$repo" refs/heads/main | cut -f1) == "$sha" ]]
export SUPER35_DATABASE="$db"
backup=$(mktemp -d /var/backups/super35-release.XXXXXXXX)
printf '%s\n' "$old" > "$backup/previous"
switch_to() {
    ln -s "$1" "$base/next.$$"
    mv -Tf "$base/next.$$" "$base/current"
}
rollback() {
    trap - ERR HUP TERM
    echo 'Activation failed, returning to previous code'
    switch_to "$old"
    systemctl restart super-35
    exit 1
}
trap rollback ERR HUP TERM
systemctl stop super-35
umask 077
snapshot "$release/src/backup.sqlite3"
umask 022
app cat "$release/src/backup.sqlite3" > "$backup/db.sqlite3"
app rm -- "$release/src/backup.sqlite3"
# Keep database backups for manual recovery. Never overwrite newer user data.
manage migrate --noinput
switch_to "$release"
systemctl start super-35
for path in / /admin/login/ /static/styles/style.css; do
    curl -fsS --retry 6 --retry-all-errors --retry-delay 2 --max-time 10 \
        --resolve super-35.ru:443:127.0.0.1 "https://super-35.ru$path" -o /dev/null
done
systemctl is-active --quiet super-35
trap - ERR HUP TERM
echo "Active: $sha"
# Keep the current and previous releases, plus recent builds.
find "$base/releases" -mindepth 1 -maxdepth 1 -type d -mtime +2 \
    ! -path "$old" ! -path "$release" -exec rm -rf -- {} +
