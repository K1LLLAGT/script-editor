#!/usr/bin/env bash
# Installed to $PREFIX/bin/script-editor by install.sh.
# install.sh rewrites the shebang to the absolute bash path under $PREFIX/bin/
# so the script runs even when PATH is minimal (e.g. from Termux:Widget).
# PYTHONPATH is set to the installed package location so Python finds the module
# without requiring a pip install or sys.path manipulation.
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}__INSTALL_DIR__"
exec python3 -m script_editor "$@"
