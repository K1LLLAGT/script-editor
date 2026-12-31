#!/usr/bin/env bash
# Termux:Widget shortcut. Copy to ~/.shortcuts/Script\ Editor.sh and chmod +x.
# install.sh rewrites the shebang of the installed launcher to an absolute path;
# the same rewrite should be applied here if you export it to $PREFIX/bin.
exec script-editor "$@"
