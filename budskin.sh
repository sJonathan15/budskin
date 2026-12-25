#!/bin/sh
# Lanza Budskin con su propio entorno de Python.
cd "$(dirname "$(readlink -f "$0")")" && exec .venv/bin/python -m budskin "$@"
