# Custom Windows Setup: Groq Whisper + Marathi/English Dictation

## 1. Speech-to-Text Provider (Groq)
- **Base URL:** `https://api.groq.com/openai/v1`
- **Model:** `whisper-large-v3`
- **Language Code:** `mr` (for Marathi) or leave blank for auto-detect

## 2. Marathi Cleanup Prompt Rule
Append to the default cleanup prompt in **Settings -> Prompts**:
- For Devanagari Marathi:
  `If the user speaks Marathi, output strictly in Devanagari Marathi script. Do not translate to English.`
- For Roman Marathi:
  `If the user speaks Marathi, write it in Roman Marathi using English letters. Do not translate to English.`

## 3. Accuracy Boost
- Add your name, city, and technical vocabulary (React, FastAPI, GitHub, VS Code) under **Voice Profile -> About you**.
- Enable **Learn from my corrections**.

## 4. 1-Click Silent Windows Launcher
Run `.\create_shortcut.ps1` in PowerShell to create a desktop shortcut that launches Notype without a terminal window.
