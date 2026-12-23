# Terminal recording for the README. Generate it from the repository root with:
#   uv sync && PATH="$PWD/.venv/bin:$PATH" vhs docs/demo.tape
# Needs vhs (https://github.com/charmbracelet/vhs), ttyd and ffmpeg.

Output docs/assets/demo.gif

Require gummybear

Set Shell bash
Set FontSize 15
Set Width 1180
Set Height 720
Set Padding 18
Set TypingSpeed 35ms
Set Theme "Catppuccin Mocha"

Type "gummybear validate --path examples/acme-ai-register"
Enter
Sleep 2s

Type "gummybear classify --path examples/acme-ai-register --explain cv-screening | tail -n 16"
Enter
Sleep 5s

Type "clear"
Enter
Type "gummybear drift examples/acme-ai-register/bom.cdx.json --path examples/acme-ai-register"
Enter
Sleep 5s
