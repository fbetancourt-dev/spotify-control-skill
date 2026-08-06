---
name: spotify-control
description: >-
  Spotify Web API playback control, smart playlist management, volume adjustment, Echo Dot Alexa audio routing,
  user top tracks discovery, and AI recommendation generation.
  Covers play-spotify and play-playlist CLI tools, OAuth 2.0 automatic token refresh, and Echo Dot Connect device management.
---

# Spotify Control, Smart Playlists & Alexa Audio Routing Skill

Universal Agent Skill for searching tracks, managing playlists, discovering user top tracks, generating AI recommendations, adjusting volume, and routing playback to Spotify Connect smart speakers (Echo Dot).

Compatible with **Google Antigravity**, **Codex**, **Claude Code**, **Cursor**, and **Agents**.

---

## Quick Reference & Commands

| Task | Command / Python Method | Notes |
|------|-------------------------|-------|
| **Search & Play Track** | `play-spotify "Hans Zimmer Cornfield Chase"` | Auto-resolves query and starts playback |
| **Playlist Daemon** | `play-playlist --start` / `--stop` / `--next` | Controls background playlist player daemon |
| **Top Tracks Discovery** | `get_user_top_tracks(limit=10)` | Queries user's top played songs from Web API |
| **AI Recommendations** | `get_recommendations(seed_tracks=[...])` | Generates recommended songs based on seed URIs |
| **Device Transfer** | `transfer_playback("Echo Dot de Francisco")` | Routes audio to Alexa smart speaker |

---

## Architecture & Integration

### 1. Hybrid Control Engine (Web API + Linux D-Bus)
- **Web API**: Executes remote playback commands, playlist creation, top tracks discovery, and recommendations via Spotify Web API (OAuth 2.0 PKCE / Authorization Code flow).
- **Linux MPRIS D-Bus**: Fallback for local desktop playback, track position seeking (`Mpris2`), and local mute controls (`play_spotify.py`).

### 2. Audio Routing Rule (Echo Dot)
- Primary target device: `Echo Dot de Francisco` (`ebf260cb-80e7-4312-bc1c-8dab4a46d6f7_amzn_1`).
- Mutes local desktop volume during Alexa streaming to eliminate duplicate audio output.

---

## Python Scripting Usage (`scripts/spotify_api_helper.py`)

```python
import sys
import os

# Import self-contained helper
skill_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(skill_dir, "scripts"))
import spotify_api_helper as spotify

# 1. Ensure valid access token (auto-refreshes if expired)
token = spotify.get_access_token()

# 2. Get User's Top Tracks
top_songs = spotify.get_user_top_tracks(limit=5, time_range="short_term")

# 3. Get Recommendations based on Top Song
recs = spotify.get_recommendations(seed_tracks=[top_songs[0]["uri"]], limit=5)

# 4. Transfer playback to Echo Dot & play recommended song
spotify.transfer_playback("Echo Dot de Francisco")
spotify.web_search_and_play(recs[0]["name"])
```

---

## References & Documentation

See [API_REFERENCE.md](file:///home/fbetancourt/.gemini/config/skills/spotify-control/references/API_REFERENCE.md) for full method signatures and configuration details.
