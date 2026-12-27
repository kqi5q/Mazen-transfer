#!/bin/bash
set -euo pipefail
FROM="$1"
TO="$2"
for item in python app app_packages Frameworks; do
  test -d "$FROM/$item"
  mkdir -p "$TO/$item"
  ditto "$FROM/$item" "$TO/$item"
done
test -f "$TO/Frameworks/Python.framework/Python"
test -f "$TO/app/garagemobile/unified.py"
test -f "$TO/app/garagemobile/upstream/ui/app.js"
test -f "$TO/app/garagemobile/upstream/engine/app.py"
