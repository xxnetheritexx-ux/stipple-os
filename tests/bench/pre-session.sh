#!/bin/bash
# What startplasma does on a first login: turn the theme's defaults into ~/.config/kdedefaults.
plasma-apply-lookandfeel --apply os.stipple.desktop 2>&1 | tail -2
rm -f ~/.config/plasma-org.kde.plasma.desktop-appletsrc
