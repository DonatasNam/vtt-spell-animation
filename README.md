# vtt-spell-animation

A Claude Code skill that makes original animated spell, item and area-template
effects as transparent WebM files for virtual tabletops (Foundry VTT, Roll20,
Owlbear Rodeo, Fantasy Grounds). Effects are built procedurally in headless
Blender and encoded with ffmpeg.

## Install

Clone into your Claude skills folder, then start a new Claude Code session:

```
git clone https://github.com/DonatasNam/vtt-spell-animation.git ~/.claude/skills/vtt-spell-animation
```

## Requirements

- Blender (tested with 5.3) on PATH, in a standard install location, or set `BLENDER`
- ffmpeg and ffprobe on PATH
- Python 3

Built and tested on Windows only.

## What is in here

- `SKILL.md` - the instructions Claude follows
- `scripts/fxkit.py` - Blender helper module: shaders, shapes, symbols, palette
- `scripts/vtt_tool.py` - the pipeline: init, build, render, sheet, palette, encode, check, done
- `assets/` - three example build scripts, the colour-picker page, and the school-of-magic symbols
- `references/` - how template shapes map to the frame
- `evals/` - test cases for the skill

Your own symbols go in `~/vtt-symbols/` as SVG files; see "Symbols" in `SKILL.md`.
