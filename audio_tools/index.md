# audio_tools — index

- `make_voice.py` — voice entry point; picks provider from `settings.json`.
- `tts.py` — TTS backends (edge free default, Kokoro offline, ElevenLabs with key).
- `voice.py` — voice helpers: provider lookup, speed, output paths.
- `narrate.py` — narration assembly from `script.txt`.
- `mix.py` — music bed, SFX and narration mixdown.

Keys live in `keys.env`; never print or commit them.
