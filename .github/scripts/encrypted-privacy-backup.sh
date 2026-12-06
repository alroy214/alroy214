#!/usr/bin/env bash
set -euo pipefail
umask 077
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cert="$GITHUB_WORKSPACE/.github/scripts/privacy-backup-recipient.pem"
out="$RUNNER_TEMP/encrypted-privacy-backups"
mkdir -p "$out"
for repo in smartphone-store Flick-n-Scroll CustomCursor Space-Invaders IOT-Pill-Dispenser Scan AutoLocationLegacy haskel-4 tests-99; do
  mirror="$work/$repo.git"
  bundle="$work/$repo.bundle"
  # No checkout, hooks, credentials, or submodule execution.
  git -c core.hooksPath=/dev/null clone --quiet --mirror "https://github.com/alroy214/$repo.git" "$mirror" >"$work/clone.log" 2>&1
  git -C "$mirror" fsck --full >"$work/fsck.log" 2>&1
  git -C "$mirror" bundle create "$bundle" --all >"$work/bundle.log" 2>&1
  git -C "$mirror" bundle verify "$bundle" >"$work/verify.log" 2>&1
  git -C "$mirror" for-each-ref --format='%(objectname) %(refname)' >"$work/$repo.refs"
  git -C "$mirror" symbolic-ref HEAD >"$work/$repo.HEAD"
  tar -C "$work" -cf "$work/$repo.tar" "$repo.bundle" "$repo.refs" "$repo.HEAD"
  openssl cms -encrypt -binary -aes-256-gcm -outform DER -in "$work/$repo.tar" -out "$out/$repo.cms" "$cert"
  openssl cms -cmsout -inform DER -in "$out/$repo.cms" -noout
  printf 'BACKUP_VERIFIED %s refs=%s bytes=%s\n' "$repo" "$(wc -l <"$work/$repo.refs")" "$(wc -c <"$out/$repo.cms")"
  rm -rf "$mirror" "$bundle" "$work/$repo.tar" "$work/$repo.refs" "$work/$repo.HEAD"
done
(cd "$out" && sha256sum -- *.cms > SHA256SUMS)
