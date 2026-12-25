#!/bin/bash
# Double-click this file on a Mac to set up your studio.
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Get it from https://www.python.org/downloads/ and double-click this file again."
  read -r -p "Press Enter to close." _; exit 1
fi
if [ -f studio.json ]; then echo "Your studio is already set up. Checking it:"; else python3 studio/pipeline.py setup; fi
echo; python3 studio/pipeline.py doctor
echo; read -r -p "Press Enter to close." _
