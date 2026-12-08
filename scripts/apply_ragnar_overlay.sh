#!/usr/bin/env bash
# Applies the Ragnar Security Workforce Management System deliverables onto an existing Horilla HR 2.5.0 clone.
# Usage: ./scripts/apply_ragnar_overlay.sh /path/to/horilla-hr

set -euo pipefail

TARGET_REPO="${1:?Usage: $0 /path/to/horilla-hr}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ ! -f "$TARGET_REPO/manage.py" ]] || [[ ! -d "$TARGET_REPO/horilla" ]]; then
  echo "ERROR: '$TARGET_REPO' does not look like a Horilla HR repository." >&2
  exit 1
fi

for app in ragnar_org ragnar_guards ragnar_compliance ragnar_deployments ragnar_payroll_ph ragnar_governance; do
  rm -rf "$TARGET_REPO/$app"
  cp -r "$SCRIPT_DIR/$app" "$TARGET_REPO/$app"
done

mkdir -p "$TARGET_REPO/docs/ragnar" "$TARGET_REPO/scripts"
cp -r "$SCRIPT_DIR/docs/." "$TARGET_REPO/docs/ragnar/"
cp "$SCRIPT_DIR/scripts/"*.sh "$TARGET_REPO/scripts/"
chmod +x "$TARGET_REPO/scripts/"*.sh
cp "$SCRIPT_DIR/docker-compose.ragnar.yml" "$TARGET_REPO/docker-compose.ragnar.yml"
cp "$SCRIPT_DIR/.env.ragnar.example" "$TARGET_REPO/.env.ragnar.example"

if git -C "$TARGET_REPO" apply --check "$SCRIPT_DIR/horilla_upstream_hooks.patch" 2>/dev/null; then
  git -C "$TARGET_REPO" apply "$SCRIPT_DIR/horilla_upstream_hooks.patch"
  echo "Applied horilla_upstream_hooks.patch cleanly."
else
  echo "NOTE: Patch already applied or target differs; verify horilla/settings/local_settings.py, horilla/urls.py, and horilla_api/urls.py."
fi

echo "Ragnar overlay successfully applied to $TARGET_REPO"
