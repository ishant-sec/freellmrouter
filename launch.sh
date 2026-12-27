#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1
exec python3 -m freellmrouter desktop --port 8080
