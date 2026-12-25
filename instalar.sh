#!/usr/bin/env bash
# Prepara Budskin. Uso: ./instalar.sh            entorno y herramienta de lectura (sin sudo)
#                        ./instalar.sh --permisos acceso al estuche sin sudo (pide tu clave una vez)
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

if [ "${1:-}" = "--permisos" ]; then
  echo "Se instalará 70-budskin.rules en /etc/udev/rules.d y se cargará el módulo sg al arrancar."
  sudo install -m 644 70-budskin.rules /etc/udev/rules.d/70-budskin.rules
  echo sg | sudo tee /etc/modules-load.d/budskin.conf >/dev/null
  sudo modprobe sg
  sudo udevadm control --reload
  echo "Listo. Desconecta el estuche, espera 10 segundos y vuelve a conectarlo."
  exit
fi

[ "$(uname)" = Linux ] || { echo "Por ahora solo funciona en Linux."; exit 1; }
for x in python3 git sg_raw; do
  command -v "$x" >/dev/null || { echo "Falta $x (sg_raw viene en el paquete sg3_utils o sg3-utils)."; exit 1; }
done

[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip --version >/dev/null 2>&1 || .venv/bin/python -m ensurepip -q
.venv/bin/python -m pip install -q -r requisitos.txt

# jl-uboot-tool habla con el chip. Se descarga de su autor en una versión exacta; no se copia en este repo.
origen=https://github.com/HeikkiRadu/jl-uboot-tool
version=ef77f9c36abf577c568684661089aadbdd4b6f59
destino=$HOME/.local/share/budskin/jl-uboot-tool
if [ "$(git -C "$destino" rev-parse HEAD 2>/dev/null)" != "$version" ]; then
  mkdir -p "$destino"
  git -C "$destino" init -q
  git -C "$destino" fetch -q --depth 1 "$origen" "$version"
  git -C "$destino" checkout -q --force FETCH_HEAD
fi

.venv/bin/python -m unittest discover -q pruebas
.venv/bin/python -c "from budskin.estuche import Estuche; f = Estuche().faltantes(); assert not f, f"
echo
echo "Listo. Pruébalo sin estuche:   ./budskin.sh --demo"
echo "Para usar el tuyo, una vez:    ./instalar.sh --permisos"
echo "Después:                       ./budskin.sh"
