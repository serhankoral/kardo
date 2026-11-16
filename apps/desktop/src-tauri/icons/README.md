# Temporary development icon

`icon-dev.svg` and the generated `icon.ico` are temporary build assets. They reuse the existing desktop's K mark and colors (`#A4E7CD` and `#13211F`) only so Windows resource compilation and Sprint 01 desktop tests can proceed. This is not an approved permanent Kardo logo or release brand asset.

Regenerate the multi-size 32-bit alpha ICO with the adjacent `generate-dev-icon.py` script. When the approved product icon is supplied, replace `icon.ico`, update or remove `icon-dev.svg` and this generator, and keep `tauri.conf.json` pointing at the new approved ICO path.
