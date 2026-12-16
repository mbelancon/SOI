#!/bin/bash
# Linux equivalent of rodar_interface.bat. Venv fora da pasta sincronizada: ~/.venvs/soi
cd "$(dirname "$0")/interface" && exec "${SOI_VENV:-$HOME/.venvs/soi}/bin/python" soi_controller.py "$@"
