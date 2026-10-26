# Requirements and your AI

| | |
|---|---|
| **Mac** | macOS only, Apple silicon or Intel. macOS 14 Sonoma or later recommended. Apple Intelligence as the AI needs macOS 26. There is no Windows or Linux version. |
| **iPhone (optional)** | Any iPhone with Safari. Yolkee runs as a Home Screen web app, not an App Store app. |
| **Tailscale** | Needed for the iPhone (free for personal use). It connects your phone to your Mac privately. Without it, Yolkee works only on the Mac itself. |
| **An AI** | At least one of: Claude Code (`claude`) signed in to your Claude plan, Codex CLI (`codex`) signed in to your ChatGPT plan, an API key (OpenAI, Anthropic, Google Gemini, DeepSeek, Kimi, OpenRouter), a local model through Ollama, or Apple Intelligence. |

## Which local AI fits your Mac

A model on your Mac is free and keeps your data at home. Yolkee reads your Mac's memory, chip and free disk,
marks every suggested model as runs well, tight or too big for it, and installs the one you pick in one tap
(Ollama included). The list is picked for what a personal agent does all day (tools over several steps,
following instructions, not being fooled by what it reads), checked against Ollama's library every week, and
the model you use is tested on your Mac by Yolkee itself.

| Tier | Models | Download |
|---|---|---|
| Light · 8 GB | Bonsai 2 4B (suggested), Bonsai 2 9B | 1.6–3.2 GB |
| Everyday · 16 GB | Gemma 4 12B, Bonsai 2 27B (suggested) | 7.7–8.3 GB |
| Strong · 32 GB and more | Nemotron 3.5 Lightning, Qwen 3.6 27B, Muse Glimmer 30B (suggested) | 18–19 GB |

With Auto (the default), what you read comes from the best AI you have: quick answers and rewording from Apple
Intelligence, everything else from your Claude or ChatGPT plan. The local model works behind them on your Mac: it
sorts your mail and your requests, condenses private notes so a cloud AI gets only what the task needs, and swaps
email addresses, phone numbers and card numbers for stand-ins. It answers you itself only for the kinds of request
it has passed Yolkee's tests for (Yolkee tests it by itself, once, when your Mac is idle) or keeps getting right
when it quietly practises your real requests (reading only, never doing), or when it's the only AI you have.

## A note on AI subscriptions

Yolkee runs the official `claude` and `codex` command-line tools on your own Mac, signed in by you, exactly as
you would in Terminal. It never reads, copies or reuses login tokens, and it never signs you in on anyone's
behalf. AI providers' rules about using subscriptions with other software change often, so check the current
terms of your plan. If in doubt, use an API key instead.

When your plan's usage runs out, Yolkee tells you and stops. It never switches to a paid API key on its own.
