#!/usr/bin/env bash
cd "$(dirname "$0")/backend"
exec ../.venv/bin/python -m uvicorn main:app --port 8000
