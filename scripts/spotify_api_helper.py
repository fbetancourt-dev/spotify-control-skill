"""
Spotify Web API Helper Module (spotify_api_helper.py)

Provides a comprehensive, universal interface for interacting with the Spotify Web API.
Supports OAuth 2.0 PKCE / Authorization Code flow, automatic token refresh, device management
via Spotify Connect (e.g., Amazon Echo / Alexa), user top tracks discovery, audio feature analysis,
listening history, library management ("Liked Songs"), and AI recommendations.
"""

from typing import Optional, List, Dict, Any, Union
import json
import os
import urllib.request
import urllib.parse
import http.server
import socketserver
import webbrowser
import time
import base64
import re

__version__: str = "1.0.0"

# File paths for configuration and OAuth token cache
CREDENTIALS_FILE: str = "/home/fbetancourt/Gemini/spotify_api.json"
CACHE_FILE: str = "/home/fbetancourt/Gemini/.spotify_api_cache.json"
REDIRECT_URI: str = "http://127.0.0.1:8888/callback"
PORT: int = 8888


def load_credentials() -> Optional[Dict[str, str]]:
    """Loads Spotify Client ID and Client Secret from file or environment variables.

    Returns:
        Optional[Dict[str, str]]: Dictionary containing 'client_id' and 'client_secret', or None if unavailable.
    """
    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")
    if client_id and client_secret:
        return {"client_id": client_id, "client_secret": client_secret}

    if not os.path.exists(CREDENTIALS_FILE):
        return None
    try:
        with open(CREDENTIALS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return None


def save_credentials(client_id: str, client_secret: str) -> None:
    """Saves Spotify Client ID and Client Secret to the local credentials JSON file.

    Args:
        client_id (str): The Spotify Application Client ID.
        client_secret (str): The Spotify Application Client Secret.
    """
    data = {
        "client_id": client_id,
        "client_secret": client_secret
    }
    with open(CREDENTIALS_FILE, "w") as f:
        json.dump(data, f, indent=4)
    print(f"Credentials saved successfully to {CREDENTIALS_FILE}.")


def get_auth_token_from_code(client_id: str, client_secret: str, code: str) -> Optional[Dict[str, Any]]:
    """Exchanges an OAuth authorization code for an access token and refresh token.

    Args:
        client_id (str): Spotify Application Client ID.
        client_secret (str): Spotify Application Client Secret.
        code (str): Authorization code returned by Spotify OAuth redirect callback.

    Returns:
        Optional[Dict[str, Any]]: Token response containing access_token, refresh_token, and expiration.
    """
    url = "https://accounts.spotify.com/api/token"
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI
    }).encode()
    
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as res:
            response_data = json.loads(res.read().decode())
            response_data["expires_at"] = int(time.time()) + response_data["expires_in"]
            return response_data
    except Exception as e:
        print(f"Error exchanging authorization code for token: {e}")
        return None


def refresh_auth_token(client_id: str, client_secret: str, refresh_token: str) -> Optional[Dict[str, Any]]:
    """Refreshes an expired OAuth access token using a valid refresh token.

    Args:
        client_id (str): Spotify Application Client ID.
        client_secret (str): Spotify Application Client Secret.
        refresh_token (str): Previously stored refresh token.

    Returns:
        Optional[Dict[str, Any]]: Updated token response dictionary with new access_token and expiration.
    """
    url = "https://accounts.spotify.com/api/token"
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token
    }).encode()
    
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as res:
            response_data = json.loads(res.read().decode())
            if "refresh_token" not in response_data:
                response_data["refresh_token"] = refresh_token
            response_data["expires_at"] = int(time.time()) + response_data["expires_in"]
            return response_data
    except Exception as e:
        print(f"Error refreshing access token: {e}")
        return None


class OAuthCallbackHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP Request Handler to capture OAuth 2.0 authorization redirect callback."""
    auth_code: Optional[str] = None
    
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def do_GET(self) -> None:
        query = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(query)
        if "code" in params:
            OAuthCallbackHandler.auth_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h1>Authentication Successful!</h1><p>You may close this browser tab and return to the terminal.</p>")
        else:
            self.send_response(400)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Authentication Failed</h1>")


def run_local_server() -> None:
    """Launches a temporary HTTP server on localhost port 8888 to receive the OAuth callback."""
    server_address = ("", PORT)
    with socketserver.TCPServer(server_address, OAuthCallbackHandler) as httpd:
        httpd.handle_request()


def authenticate_spotify(client_id: str, client_secret: str) -> Optional[Dict[str, Any]]:
    """Executes full interactive browser OAuth 2.0 flow with all required Spotify scopes.

    Args:
        client_id (str): Spotify Application Client ID.
        client_secret (str): Spotify Application Client Secret.

    Returns:
        Optional[Dict[str, Any]]: Token dictionary on success, or None on failure.
    """
    scope = (
        "user-modify-playback-state "
        "user-read-playback-state "
        "playlist-modify-private "
        "playlist-modify-public "
        "user-top-read "
        "user-read-recently-played "
        "user-library-read "
        "user-library-modify"
    )
    auth_url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": scope
    })
    
    print("Opening browser for Spotify authentication...")
    webbrowser.open(auth_url)
    run_local_server()
    
    code = OAuthCallbackHandler.auth_code
    if not code:
        print("Failed to obtain OAuth authorization code.")
        return None
        
    tokens = get_auth_token_from_code(client_id, client_secret, code)
    if tokens:
        with open(CACHE_FILE, "w") as f:
            json.dump(tokens, f)
        print("Authentication successful! Token cached locally.")
        return tokens
    return None


def get_access_token() -> Optional[Dict[str, Any]]:
    """Retrieves a valid OAuth 2.0 access token, automatically refreshing if expired (>1h).

    Returns:
        Optional[Dict[str, Any]]: Active token dictionary containing 'access_token', or None if unauthenticated.
    """
    creds = load_credentials()
    if not creds:
        print_setup_instructions()
        return None
        
    client_id = creds["client_id"]
    client_secret = creds["client_secret"]
    
    if not os.path.exists(CACHE_FILE):
        return authenticate_spotify(client_id, client_secret)
        
    try:
        with open(CACHE_FILE, "r") as f:
            tokens = json.load(f)
    except Exception:
        return authenticate_spotify(client_id, client_secret)
        
    if tokens.get("expires_at", 0) < time.time() + 60:
        print("OAuth token expired. Refreshing token...")
        new_tokens = refresh_auth_token(client_id, client_secret, tokens["refresh_token"])
        if new_tokens:
            with open(CACHE_FILE, "w") as f:
                json.dump(new_tokens, f)
            return new_tokens
        else:
            print("Token refresh failed. Re-authenticating...")
            return authenticate_spotify(client_id, client_secret)
            
    return tokens


def make_spotify_api_request(url: str, method: str = "GET", body: Optional[Dict[str, Any]] = None) -> Union[Dict[str, Any], bool, None]:
    """Centralized HTTP request helper wrapper with bearer token headers and error parsing.

    Args:
        url (str): Target Spotify API endpoint URL.
        method (str): HTTP method ('GET', 'POST', 'PUT', 'DELETE').
        body (Optional[Dict[str, Any]]): JSON request body payload.

    Returns:
        Union[Dict[str, Any], bool, None]: Parsed JSON response object, True for 204 No Content, or None on error.
    """
    tokens = get_access_token()
    if not tokens:
        print("Error: Invalid or missing API credentials.")
        return None
        
    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "Content-Type": "application/json"
    }
    
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req) as res:
            status = res.status
            if status in [200, 201]:
                return json.loads(res.read().decode())
            elif status in [204]:
                return True
    except urllib.error.HTTPError as e:
        err_body = e.read().decode()
        if e.code == 204:
            return True
        print(f"Spotify API Error ({e.code}): {err_body}")
        return None
    except Exception as e:
        print(f"Request Exception: {e}")
        return None


def print_setup_instructions() -> None:
    """Prints user instructions for setting up Spotify Developer Application credentials."""
    print("\n" + "!"*60)
    print("SPOTIFY API CREDENTIALS SETUP INSTRUCTIONS")
    print("!"*60)
    print("1. Log in to Spotify Developer Dashboard: https://developer.spotify.com/dashboard")
    print("2. Click 'Create App' and register an application name.")
    print("3. In App Settings, add Redirect URI: http://127.0.0.1:8888/callback")
    print(f"4. Save Client ID and Client Secret in: {CREDENTIALS_FILE}")
    print("!"*60 + "\n")


def list_connect_devices() -> List[Dict[str, Any]]:
    """Discovers and prints all active Spotify Connect devices on the user's Wi-Fi network.

    Returns:
        List[Dict[str, Any]]: List of device dictionary objects.
    """
    url = "https://api.spotify.com/v1/me/player/devices"
    res = make_spotify_api_request(url)
    if res and isinstance(res, dict) and "devices" in res:
        print("\n=== Spotify Connect Wi-Fi Devices ===")
        for d in res["devices"]:
            active_marker = " (ACTIVE)" if d.get("is_active") else ""
            print(f"- {d['name']} [ID: {d['id']}] ({d['type']}){active_marker}")
        return res["devices"]
    else:
        print("No active Spotify Connect devices found.")
        return []


def transfer_playback(device_name_or_id: str) -> bool:
    """Transfers current Spotify playback context to a target Spotify Connect device.

    Args:
        device_name_or_id (str): Target device name (e.g. 'Echo Dot de Francisco') or device ID.

    Returns:
        bool: True if transfer succeeded, False otherwise.
    """
    devices = list_connect_devices()
    target_id: Optional[str] = None
    
    for d in devices:
        if d["id"] == device_name_or_id:
            target_id = d["id"]
            break
            
    if not target_id:
        for d in devices:
            if device_name_or_id.lower() in d["name"].lower():
                target_id = d["id"]
                break
                
    if not target_id:
        print(f"Device '{device_name_or_id}' not found in active Connect devices list.")
        return False
        
    url = "https://api.spotify.com/v1/me/player"
    body = {"device_ids": [target_id], "play": True}
    res = make_spotify_api_request(url, method="PUT", body=body)
    if res:
        print(f"Playback successfully transferred to device: {device_name_or_id}")
        return True
    else:
        print("Failed to transfer playback.")
        return False


def web_search_and_play(query: str) -> bool:
    """Resolves track search query and initiates playback on target device.

    Args:
        query (str): Search string for song, artist, or album.

    Returns:
        bool: True if playback started, False otherwise.
    """
    search_url = f"https://api.spotify.com/v1/search?q={urllib.parse.quote(query)}&type=track&limit=1"
    res = make_spotify_api_request(search_url)
    if not res or not isinstance(res, dict) or "tracks" not in res or not res["tracks"]["items"]:
        print(f"No tracks found matching query: '{query}'")
        return False
        
    track = res["tracks"]["items"][0]
    track_uri = track["uri"]
    artist_name = track["artists"][0]["name"]
    track_name = track["name"]
    
    print(f"Found: '{track_name}' by {artist_name}")
    
    play_url = "https://api.spotify.com/v1/me/player/play"
    body = {"uris": [track_uri]}
    play_res = make_spotify_api_request(play_url, method="PUT", body=body)
    if play_res:
        print(f"Playing '{track_name}' by {artist_name} via Web API.")
        return True
    return False


def web_print_info() -> None:
    """Queries and formats active player status details (track title, artist, volume, shuffle)."""
    url = "https://api.spotify.com/v1/me/player"
    res = make_spotify_api_request(url)
    if not res or not isinstance(res, dict):
        print("Spotify Connect: No active playback session or device paused/offline.")
        return
        
    if "item" not in res or res["item"] is None:
        print("Spotify Connect: No track currently playing.")
        return
        
    item = res["item"]
    title = item["name"]
    artists = ", ".join([a["name"] for a in item["artists"]])
    album = item["album"]["name"]
    
    status = "Playing" if res.get("is_playing") else "Paused"
    vol_percent = res["device"]["volume_percent"] if "device" in res and res["device"] else 0
    shuffle_status = "On" if res.get("shuffle_state") else "Off"
    
    repeat_map = {"off": "None", "track": "Track", "context": "Playlist"}
    repeat_status = repeat_map.get(res.get("repeat_state"), "Unknown")
    
    progress_ms = res.get("progress_ms", 0)
    duration_ms = item.get("duration_ms", 1)
    
    def format_time_ms(ms: int) -> str:
        seconds = int(ms / 1000)
        m, s = divmod(seconds, 60)
        return f"{m:02d}:{s:02d}"
        
    cur_str = format_time_ms(progress_ms)
    dur_str = format_time_ms(duration_ms)
    rem_str = format_time_ms(duration_ms - progress_ms)
    
    progress_ratio = min(max(progress_ms / duration_ms, 0.0), 1.0)
    bar_length = 20
    pos = int(progress_ratio * bar_length)
    bar = "=" * pos + ">" + "-" * (bar_length - pos - 1) if pos < bar_length else "=" * bar_length
    
    print(f"\nTitle:   {title}")
    print(f"Artist:  {artists}")
    print(f"Album:   {album}")
    print(f"Status:  {status} (Volume: {vol_percent}%, Shuffle: {shuffle_status}, Repeat: {repeat_status})")
    print(f"Time:    {cur_str} [{bar}] {dur_str} (-{rem_str})\n")


def web_seek(seconds: Union[int, float]) -> bool:
    """Seeks to timestamp position in seconds within current track."""
    ms = int(float(seconds) * 1000)
    url = f"https://api.spotify.com/v1/me/player/seek?position_ms={ms}"
    return make_spotify_api_request(url, method="PUT") is not None


def web_set_position(seconds: Union[int, float]) -> bool:
    """Alias for seeking to specific position in seconds."""
    return web_seek(seconds)


def web_set_volume(percent: Union[int, float, str]) -> bool:
    """Sets player volume level (0-100%)."""
    val = max(0, min(100, int(percent)))
    url = f"https://api.spotify.com/v1/me/player/volume?volume_percent={val}"
    return make_spotify_api_request(url, method="PUT") is not None


def web_set_shuffle(on_off: Union[bool, str, int]) -> bool:
    """Enables or disables shuffle playback mode."""
    state = "true" if str(on_off).lower() in ["on", "true", "1"] else "false"
    url = f"https://api.spotify.com/v1/me/player/shuffle?state={state}"
    return make_spotify_api_request(url, method="PUT") is not None


def web_set_repeat(mode: str) -> bool:
    """Sets playback repeat mode ('track', 'context'/'playlist', or 'off')."""
    m = mode.lower()
    if m in ["track", "song"]:
        rep = "track"
    elif m in ["context", "playlist", "all", "on"]:
        rep = "context"
    else:
        rep = "off"
        
    url = f"https://api.spotify.com/v1/me/player/repeat?state={rep}"
    return make_spotify_api_request(url, method="PUT") is not None


def web_play_pause() -> bool:
    """Toggles play/pause state for active Spotify player session."""
    info_url = "https://api.spotify.com/v1/me/player"
    res = make_spotify_api_request(info_url)
    if res and isinstance(res, dict) and res.get("is_playing"):
        return make_spotify_api_request("https://api.spotify.com/v1/me/player/pause", method="PUT") is not None
    else:
        return make_spotify_api_request("https://api.spotify.com/v1/me/player/play", method="PUT") is not None


def web_next() -> bool:
    """Skips to the next track in queue."""
    return make_spotify_api_request("https://api.spotify.com/v1/me/player/next", method="POST") is not None


def web_prev() -> bool:
    """Returns to previous track in queue."""
    return make_spotify_api_request("https://api.spotify.com/v1/me/player/previous", method="POST") is not None


def create_web_playlist(name: str, track_queries: List[str]) -> Optional[str]:
    """Creates a new playlist and populates it with track search queries.

    Args:
        name (str): Playlist name.
        track_queries (List[str]): List of song/artist search strings.

    Returns:
        Optional[str]: Created playlist URI on success, or None on failure.
    """
    user_url = "https://api.spotify.com/v1/me"
    user_res = make_spotify_api_request(user_url)
    if not user_res or not isinstance(user_res, dict) or "id" not in user_res:
        print("Error: Could not retrieve current user profile.")
        return None
        
    user_id = user_res["id"]
    create_url = f"https://api.spotify.com/v1/users/{user_id}/playlists"
    body = {
        "name": name,
        "description": "Created automatically via Spotify AI Agent Skill",
        "public": False
    }
    
    pl_res = make_spotify_api_request(create_url, method="POST", body=body)
    if not pl_res or not isinstance(pl_res, dict) or "id" not in pl_res:
        print("Error creating playlist.")
        return None
        
    playlist_id = pl_res["id"]
    playlist_uri = pl_res["uri"]
    print(f"Playlist '{name}' created successfully (ID: {playlist_id}).")
    
    track_uris: List[str] = []
    for q in track_queries:
        search_url = f"https://api.spotify.com/v1/search?q={urllib.parse.quote(q)}&type=track&limit=1"
        s_res = make_spotify_api_request(search_url)
        if s_res and isinstance(s_res, dict) and "tracks" in s_res and s_res["tracks"]["items"]:
            t = s_res["tracks"]["items"][0]
            track_uris.append(t["uri"])
            print(f"  Adding: '{t['name']}' by {t['artists'][0]['name']}")
            
    if track_uris:
        add_url = f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks"
        add_res = make_spotify_api_request(add_url, method="POST", body={"uris": track_uris})
        if add_res:
            print(f"Successfully added {len(track_uris)} tracks to playlist.")
            return playlist_uri
            
    return playlist_uri


def web_play_context(context_uri: str) -> bool:
    """Initiates playback of a Spotify URI context (playlist, album, artist).

    Args:
        context_uri (str): Target Spotify context URI (e.g. 'spotify:playlist:xyz').

    Returns:
        bool: True if playback started successfully, False otherwise.
    """
    play_url = "https://api.spotify.com/v1/me/player/play"
    body = {"context_uri": context_uri}
    res = make_spotify_api_request(play_url, method="PUT", body=body)
    if res:
        print(f"Playing context: {context_uri}")
        return True
    return False


def get_user_top_tracks(limit: int = 20, time_range: str = "medium_term") -> List[Dict[str, str]]:
    """Fetches user's top played tracks from Spotify Web API.

    Args:
        limit (int): Number of tracks to return (max 50).
        time_range (str): 'short_term' (~4 weeks), 'medium_term' (~6 months), 'long_term' (years).

    Returns:
        List[Dict[str, str]]: List of track info dictionaries (name, artist, album, uri).
    """
    url = f"https://api.spotify.com/v1/me/top/tracks?limit={limit}&time_range={time_range}"
    res = make_spotify_api_request(url)
    if not res or not isinstance(res, dict) or "items" not in res:
        print("Error fetching user's top tracks.")
        return []
    
    tracks: List[Dict[str, str]] = []
    for item in res["items"]:
        artist = item["artists"][0]["name"] if item.get("artists") else "Unknown Artist"
        tracks.append({
            "name": item["name"],
            "artist": artist,
            "album": item["album"]["name"] if item.get("album") else "",
            "uri": item["uri"]
        })
    return tracks


def get_audio_features(track_id_or_uri: str) -> Optional[Dict[str, Any]]:
    """Fetches audio feature metrics (BPM, energy, valence, instrumentalness, danceability).

    Args:
        track_id_or_uri (str): Spotify track ID or URI.

    Returns:
        Optional[Dict[str, Any]]: Audio feature metrics or None.
    """
    clean_id = track_id_or_uri.split(":")[-1]
    url = f"https://api.spotify.com/v1/audio-features/{clean_id}"
    res = make_spotify_api_request(url)
    if not res or not isinstance(res, dict):
        print("Error fetching audio features for track.")
        return None
        
    return {
        "id": res.get("id"),
        "bpm": round(res.get("tempo", 0), 1),
        "energy": round(res.get("energy", 0), 2),
        "danceability": round(res.get("danceability", 0), 2),
        "valence": round(res.get("valence", 0), 2),
        "instrumentalness": round(res.get("instrumentalness", 0), 2),
        "acousticness": round(res.get("acousticness", 0), 2),
        "loudness": res.get("loudness", 0)
    }


def get_recently_played(limit: int = 20) -> List[Dict[str, str]]:
    """Fetches user's recently played tracks history across all devices.

    Args:
        limit (int): Number of recent items to retrieve.

    Returns:
        List[Dict[str, str]]: List of recently played track dictionaries.
    """
    url = f"https://api.spotify.com/v1/me/player/recently-played?limit={limit}"
    res = make_spotify_api_request(url)
    if not res or not isinstance(res, dict) or "items" not in res:
        print("Error fetching recently played tracks.")
        return []
        
    tracks: List[Dict[str, str]] = []
    for item in res["items"]:
        track = item.get("track", {})
        artist = track["artists"][0]["name"] if track.get("artists") else "Unknown Artist"
        tracks.append({
            "name": track.get("name", ""),
            "artist": artist,
            "album": track.get("album", {}).get("name", ""),
            "played_at": item.get("played_at", ""),
            "uri": track.get("uri", "")
        })
    return tracks


def get_saved_tracks(limit: int = 20) -> List[Dict[str, str]]:
    """Fetches user's Liked Songs library tracks.

    Args:
        limit (int): Number of tracks to retrieve.

    Returns:
        List[Dict[str, str]]: List of saved track dictionaries.
    """
    url = f"https://api.spotify.com/v1/me/tracks?limit={limit}"
    res = make_spotify_api_request(url)
    if not res or not isinstance(res, dict) or "items" not in res:
        print("Error fetching user saved tracks.")
        return []
        
    tracks: List[Dict[str, str]] = []
    for item in res["items"]:
        track = item.get("track", {})
        artist = track["artists"][0]["name"] if track.get("artists") else "Unknown Artist"
        tracks.append({
            "name": track.get("name", ""),
            "artist": artist,
            "album": track.get("album", {}).get("name", ""),
            "added_at": item.get("added_at", ""),
            "uri": track.get("uri", "")
        })
    return tracks


def save_track_to_library(track_id_or_uri: str) -> bool:
    """Saves a track to the user's Liked Songs library.

    Args:
        track_id_or_uri (str): Spotify track ID or URI.

    Returns:
        bool: True if saved successfully, False otherwise.
    """
    clean_id = track_id_or_uri.split(":")[-1]
    url = f"https://api.spotify.com/v1/me/tracks?ids={clean_id}"
    res = make_spotify_api_request(url, method="PUT")
    if res:
        print(f"Track {clean_id} successfully saved to Liked Songs.")
        return True
    return False


def remove_track_from_library(track_id_or_uri: str) -> bool:
    """Removes a track from the user's Liked Songs library.

    Args:
        track_id_or_uri (str): Spotify track ID or URI.

    Returns:
        bool: True if removed successfully, False otherwise.
    """
    clean_id = track_id_or_uri.split(":")[-1]
    url = f"https://api.spotify.com/v1/me/tracks?ids={clean_id}"
    res = make_spotify_api_request(url, method="DELETE")
    if res:
        print(f"Track {clean_id} removed from Liked Songs.")
        return True
    return False


def get_recommendations(
    seed_tracks: Optional[List[str]] = None,
    seed_artists: Optional[List[str]] = None,
    seed_genres: Optional[List[str]] = None,
    limit: int = 20
) -> List[Dict[str, str]]:
    """Generates track recommendations based on seed tracks, artists, or genres.

    Args:
        seed_tracks (Optional[List[str]]): List of track URIs or IDs.
        seed_artists (Optional[List[str]]): List of artist URIs or IDs.
        seed_genres (Optional[List[str]]): List of genre strings.
        limit (int): Number of recommendations to return.

    Returns:
        List[Dict[str, str]]: Recommended track dictionaries.
    """
    params = [f"limit={limit}"]
    if seed_tracks:
        params.append(f"seed_tracks={','.join(seed_tracks[:5])}")
    if seed_artists:
        params.append(f"seed_artists={','.join(seed_artists[:5])}")
    if seed_genres:
        params.append(f"seed_genres={','.join(seed_genres[:5])}")
        
    url = f"https://api.spotify.com/v1/recommendations?{'&'.join(params)}"
    res = make_spotify_api_request(url)
    if not res or not isinstance(res, dict) or "tracks" not in res:
        print("Error fetching recommendations.")
        return []
        
    tracks: List[Dict[str, str]] = []
    for item in res["tracks"]:
        artist = item["artists"][0]["name"] if item.get("artists") else "Unknown Artist"
        tracks.append({
            "name": item["name"],
            "artist": artist,
            "album": item["album"]["name"] if item.get("album") else "",
            "uri": item["uri"]
        })
    return tracks
