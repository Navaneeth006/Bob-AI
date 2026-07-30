# Mark-L Cinematic UI v2

## What changed

- Replaced the permanent radar/dashboard UI with a clean cinematic interface.
- Added a central animated particle sphere.
- Added real playback-amplitude animation while the assistant speaks.
- Added a floating response card on the right.
- Moved history, workflows, calendar, files, camera, remote connection, metrics, content and settings into hidden glass panels.
- Preserved the public `JarvisUI` API used by `main.py`.
- Preserved first-run Gemini setup, mute, interrupt, file upload, remote QR, camera preview and system metrics.
- Kept the previous UI as `ui_backup.py`.

## Install

From the project folder:

```cmd
pip install -r requirements.txt
```

The new enhanced particle renderer uses `PyQt6-WebEngine`. If WebEngine cannot load, the UI automatically uses a built-in PyQt particle renderer instead.

## Run

```cmd
python main.py
```

## Shortcuts

- `F4` — microphone mute/unmute
- `F11` — fullscreen
- `Esc` — close the active floating panel
- `Enter` — send the typed command

## Important files

- `ui.py` — redesigned PyQt6 desktop shell and backend compatibility layer
- `ui_assets/index.html` — local particle-renderer page
- `ui_assets/style.css` — renderer-page styles
- `ui_assets/particle_orb.js` — particle sphere and state/audio animation
- `ui_backup.py` — untouched previous interface

## Supported visual states

`INITIALISING`, `IDLE`, `LISTENING`, `THINKING`, `PROCESSING`, `WORKING`, `SPEAKING`, `MUTED`, `ERROR`, and `SLEEPING`.
