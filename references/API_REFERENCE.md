# Spotify Control API Reference

Universal Python helper module (`spotify_api_helper.py`) for controlling Spotify Web API, playback, connect devices, user top tracks, audio features, recently played tracks, library management, and recommendations.

## Credentials & Authentication

- **Credentials File**: `/home/fbetancourt/Gemini/spotify_api.json` (contains `client_id` and `client_secret`).
- **OAuth Cache**: `/home/fbetancourt/Gemini/.spotify_api_cache.json` (auto-refreshed access and refresh tokens).
- **Callback URI**: `http://127.0.0.1:8888/callback`
- **OAuth Scopes**: `user-modify-playback-state user-read-playback-state playlist-modify-private playlist-modify-public user-top-read user-read-recently-played user-library-read user-library-modify`

---

## Core API Methods

### 1. `get_access_token()`
Retrieves a valid OAuth 2.0 access token. Automatically refreshes token if expired (> 1 hour).

### 2. `web_search_and_play(query, device_id=None)`
Searches Spotify for `query` (track or artist) and triggers playback on target device.

### 3. `list_connect_devices()`
Returns a list of active Spotify Connect devices (e.g. `Echo Dot de Francisco`).

### 4. `transfer_playback(device_name_or_id)`
Transfers playback to specified device (e.g. `"Echo Dot de Francisco"`).

### 5. `get_user_top_tracks(limit=20, time_range="medium_term")`
Queries user's top played tracks.
- `time_range`: `'short_term'` (4 weeks), `'medium_term'` (6 months), `'long_term'` (years).

### 6. `get_audio_features(track_id_or_uri)`
Returns audio feature metrics: `bpm` (tempo), `energy`, `valence` (positivity), `danceability`, `instrumentalness`, `acousticness`.

### 7. `get_recently_played(limit=20)`
Fetches user's recently played track history with timestamps across all devices.

### 8. `get_saved_tracks(limit=20)` / `save_track_to_library(track_id_or_uri)` / `remove_track_from_library(track_id_or_uri)`
Library management for Liked Songs ("Me Gusta").

### 9. `get_recommendations(seed_tracks=None, seed_artists=None, seed_genres=None, limit=20)`
Generates algorithmic recommendations based on seed URIs.

### 10. Playback Control
- `web_play_pause()`: Toggle play/pause.
- `web_next()`: Skip to next track.
- `web_prev()`: Return to previous track.
- `web_seek(seconds)`: Seek to timestamp in seconds.
- `web_set_volume(percent)`: Set volume (0-100%).
- `web_set_shuffle(on_off)`: Enable/disable shuffle mode.
- `web_set_repeat(mode)`: Set repeat mode (`"track"`, `"context"`, `"off"`).
