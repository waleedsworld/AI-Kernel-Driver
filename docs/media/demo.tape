# VHS tape — records the AI-Kernel-Driver CLI in action.
# Regenerate with:  vhs docs/media/demo.tape

Output docs/media/demo.gif

Set Shell "bash"
Set FontSize 15
Set Width 1180
Set Height 760
Set Padding 18
Set Theme "Catppuccin Mocha"
Set TypingSpeed 45ms
Set PlaybackSpeed 1.0

# --- setup (hidden): put the installed `aikd` on PATH ---
Hide
Type "export PATH=/tmp/aikd-venv/bin:$PATH; clear"
Enter
Sleep 400ms
Show

# --- 1. the hero: live anomaly dashboard ---
Type "aikd monitor --demo --samples 22 --interval 0.12"
Sleep 500ms
Enter
Sleep 5s

# --- 2. proactive breach forecasting ---
Type "aikd forecast --demo --samples 30"
Sleep 400ms
Enter
Sleep 3s

# --- 3. terminal sparklines ---
Type "aikd chart --demo --samples 40"
Sleep 400ms
Enter
Sleep 3s

# --- 4. LLM self-consistency / hallucination signal ---
Type `aikd consistency --answer "Paris" --answer "Paris" --answer "Lyon" --plain`
Sleep 400ms
Enter
Sleep 2500ms

Type "clear"
Enter
Sleep 500ms
