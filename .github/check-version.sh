#!/bin/sh
# Every file that names the version must name the same one, and so must a tag.
set -e
want=$(sed -n 's/^## \([0-9.]*\) .*/\1/p' CHANGELOG.md | head -1)
check() { # file, text that must be in it
  grep -qF -- "$2" "$1" || { echo "$1 does not say version $want"; exit 1; }
}
check README.md "**Version $want**"
check app/frontend/package.json "\"version\": \"$want\""
check app/backend/config/settings/base.py "\"VERSION\": \"$want\""
check app/infra/.env.prod.example "SPIMIS_VERSION=$want"
head -4 app/frontend/package-lock.json | grep -qF "\"version\": \"$want\"" || { echo "package-lock.json is not renewed"; exit 1; }
case "$GITHUB_REF" in
  refs/tags/v*) [ "$GITHUB_REF" = "refs/tags/v$want" ] || { echo "The tag is not v$want"; exit 1; } ;;
esac
echo "Version $want"
