#!/bin/sh
# Linux / terminal users: sh setup.sh
cd "$(dirname "$0")" || exit 1
[ -f studio.json ] || python3 studio/pipeline.py setup
python3 studio/pipeline.py doctor
