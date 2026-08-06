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

CREDENTIALS_FILE = "/home/fbetancourt/Gemini/spotify_api.json"
CACHE_FILE = "/home/fbetancourt/Gemini/.spotify_api_cache.json"
REDIRECT_URI = "http://127.0.0.1:8888/callback"
PORT = 8888

def load_credentials():
    if not os.path.exists(CREDENTIALS_FILE):
        return None
    try:
        with open(CREDENTIALS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return None

def save_credentials(client_id, client_secret):
    data = {
        "client_id": client_id,
        "client_secret": client_secret
    }
    with open(CREDENTIALS_FILE, "w") as f:
        json.dump(data, f, indent=4)
    print(f"Credenciales guardadas en {CREDENTIALS_FILE} con éxito.")

def get_auth_token_from_code(client_id, client_secret, code):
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
        print(f"Error getting token: {e}")
        return None

def refresh_auth_token(client_id, client_secret, refresh_token):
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
        print(f"Error refreshing token: {e}")
        return None

class OAuthCallbackHandler(http.server.SimpleHTTPRequestHandler):
    auth_code = None
    
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        query = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(query)
        if "code" in params:
            OAuthCallbackHandler.auth_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h1>Autenticacion Exitosa!</h1><p>Ya puedes cerrar esta ventana y regresar a la terminal.</p>")
        else:
            self.send_response(400)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Error de autenticacion</h1>")

def run_local_server():
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), OAuthCallbackHandler) as httpd:
        # Set timeout to handle request
        httpd.handle_request()

def authenticate_spotify(client_id, client_secret):
    scope = "user-modify-playback-state user-read-playback-state playlist-modify-private playlist-modify-public user-top-read"
    auth_url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": scope
    })
    
    print("\n" + "="*50)
    print("AUTENTICACIÓN CON SPOTIFY API")
    print("="*50)
    print("Abriendo navegador para iniciar sesión...")
    print(f"Si no se abre automáticamente, visita esta URL:\n{auth_url}\n")
    
    webbrowser.open(auth_url)
    
    print("Esperando código de autorización de Spotify...")
    # Reset auth_code class variable
    OAuthCallbackHandler.auth_code = None
    run_local_server()
    
    code = OAuthCallbackHandler.auth_code
    if code:
        tokens = get_auth_token_from_code(client_id, client_secret, code)
        if tokens:
            with open(CACHE_FILE, "w") as f:
                json.dump(tokens, f)
            print("Autenticación completada con éxito y guardada en caché.")
            return tokens
    print("Error en la autenticación.")
    return None

def get_access_token():
    creds = load_credentials()
    if not creds:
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
        
    # Check if expired
    if tokens.get("expires_at", 0) < time.time() + 60:
        print("El token ha expirado. Refrescando...")
        new_tokens = refresh_auth_token(client_id, client_secret, tokens["refresh_token"])
        if new_tokens:
            with open(CACHE_FILE, "w") as f:
                json.dump(new_tokens, f)
            return new_tokens
        else:
            print("No se pudo refrescar el token. Reautenticando...")
            return authenticate_spotify(client_id, client_secret)
            
    return tokens

def make_spotify_api_request(url, method="GET", body=None):
    tokens = get_access_token()
    if not tokens:
        print("Error: No se pudieron obtener las credenciales de la API.")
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
        print(f"API Error ({e.code}): {err_body}")
        return None
    except Exception as e:
        print(f"Request Error: {e}")
        return None

def print_setup_instructions():
    print("\n" + "!"*60)
    print("CONFIGURACIÓN DE CREDENCIALES DE SPOTIFY API (GRATIS)")
    print("!"*60)
    print("Para usar las funciones de Spotify Connect (como tus Alexas Wi-Fi):")
    print("1. Inicia sesión en: https://developer.spotify.com/dashboard")
    print("2. Haz clic en 'Create App'")
    print("3. Ponle un nombre (ej: 'Control CLI') y añade la URL de redirección:")
    print("   http://localhost:8888/callback")
    print("4. Guarda la app y copia tu 'Client ID' y 'Client Secret'.")
    print("5. Crea el archivo de credenciales corriendo:")
    print(f"   python3 /home/fbetancourt/Gemini/play_spotify.py --setup-api <CLIENT_ID> <CLIENT_SECRET>")
    print("!"*60 + "\n")

def list_connect_devices():
    creds = load_credentials()
    if not creds:
        print_setup_instructions()
        return
        
    url = "https://api.spotify.com/v1/me/player/devices"
    res = make_spotify_api_request(url)
    if res and "devices" in res:
        print("\n=== Spotify Connect Wi-Fi Devices ===")
        if not res["devices"]:
            print("No se encontraron dispositivos activos de Spotify Connect en la red.")
        for d in res["devices"]:
            active = " (ACTIVE)" if d["is_active"] else ""
            print(f"- {d['name']} [ID: {d['id']}] ({d['type']}){active}")
    else:
        print("No se pudieron consultar los dispositivos. Asegúrate de tener la app abierta en algún lado.")

def transfer_playback(device_name_or_id):
    creds = load_credentials()
    if not creds:
        print_setup_instructions()
        return False
        
    url = "https://api.spotify.com/v1/me/player/devices"
    res = make_spotify_api_request(url)
    if not res or "devices" not in res:
        print("No se pudo obtener la lista de dispositivos.")
        return False
        
    device_id = None
    for d in res["devices"]:
        if d["id"] == device_name_or_id or d["name"].lower() == device_name_or_id.lower():
            device_id = d["id"]
            break
            
    if not device_id:
        print(f"Error: No se encontró el dispositivo '{device_name_or_id}' en Spotify Connect.")
        return False
        
    transfer_url = "https://api.spotify.com/v1/me/player"
    body = {
        "device_ids": [device_id],
        "play": True
    }
    
    success = make_spotify_api_request(transfer_url, method="PUT", body=body)
    if success:
        print(f"Reproducción transferida con éxito al dispositivo Connect: {device_name_or_id}")
        return True
    else:
        print("No se pudo transferir la reproducción.")
        return False

def web_search_and_play(query):
    url_query = urllib.parse.quote(query)
    search_url = f"https://api.spotify.com/v1/search?q={url_query}&type=track&limit=1"
    res = make_spotify_api_request(search_url)
    if not res or "tracks" not in res or not res["tracks"]["items"]:
        print(f"No se encontró ninguna canción para la búsqueda: '{query}'")
        return False
        
    track_uri = res["tracks"]["items"][0]["uri"]
    track_name = res["tracks"]["items"][0]["name"]
    artist_name = res["tracks"]["items"][0]["artists"][0]["name"]
    print(f"Encontrada: '{track_name}' por {artist_name}")
    
    play_url = "https://api.spotify.com/v1/me/player/play"
    body = {"uris": [track_uri]}
    success = make_spotify_api_request(play_url, method="PUT", body=body)
    if success:
        print("Reproduciendo en tu dispositivo activo...")
        return True
    else:
        print("Error al iniciar reproducción. Asegúrate de que Spotify esté abierto y activo.")
        return False

def web_print_info():
    url = "https://api.spotify.com/v1/me/player"
    res = make_spotify_api_request(url)
    if not res or not isinstance(res, dict):
        print("Spotify Connect: No hay reproducción activa o Spotify está pausado/cerrado.")
        return
        
    if "item" not in res or res["item"] is None:
        print("Spotify Connect: No se está reproduciendo ninguna canción.")
        return
        
    item = res["item"]
    title = item["name"]
    artists = ", ".join([a["name"] for a in item["artists"]])
    album = item["album"]["name"]
    
    status = "Playing" if res["is_playing"] else "Paused"
    vol_percent = res["device"]["volume_percent"] if "device" in res and res["device"] else 0
    shuffle_status = "On" if res["shuffle_state"] else "Off"
    
    repeat_map = {"off": "None", "track": "Track", "context": "Playlist"}
    repeat_status = repeat_map.get(res["repeat_state"], "None")
    
    pos_ms = res["progress_ms"]
    length_ms = item["duration_ms"]
    
    def format_time_ms(ms):
        seconds = int(ms / 1000)
        minutes = seconds // 60
        seconds = seconds % 60
        return f"{minutes:02d}:{seconds:02d}"
        
    pos_str = format_time_ms(pos_ms)
    len_str = format_time_ms(length_ms)
    remaining_ms = max(0, length_ms - pos_ms)
    rem_str = format_time_ms(remaining_ms)
    
    percent = int((pos_ms / length_ms) * 20) if length_ms > 0 else 0
    bar = "=" * percent + ">" + "-" * (20 - percent - 1)
    bar = bar[:20]
    
    print(f"Title:   {title}")
    print(f"Artist:  {artists}")
    print(f"Album:   {album}")
    print(f"Status:  {status} (Volume: {vol_percent}%, Shuffle: {shuffle_status}, Repeat: {repeat_status})")
    print(f"Time:    {pos_str} [{bar}] {len_str} (-{rem_str})")

def web_seek(seconds):
    url = "https://api.spotify.com/v1/me/player"
    res = make_spotify_api_request(url)
    if not res or "progress_ms" not in res:
        print("No se pudo obtener la posición actual.")
        return False
        
    new_pos_ms = max(0, res["progress_ms"] + int(seconds * 1000))
    seek_url = f"https://api.spotify.com/v1/me/player/seek?position_ms={new_pos_ms}"
    success = make_spotify_api_request(seek_url, method="PUT")
    if success:
        print(f"Posición ajustada en {seconds} segundos.")
        return True
    return False

def web_set_position(seconds):
    pos_ms = int(seconds * 1000)
    seek_url = f"https://api.spotify.com/v1/me/player/seek?position_ms={pos_ms}"
    success = make_spotify_api_request(seek_url, method="PUT")
    if success:
        print(f"Posición ajustada a {seconds} segundos.")
        return True
    return False

def web_set_volume(percent):
    try:
        val = int(percent)
        if val < 0 or val > 100:
            print("El volumen debe ser entre 0 y 100.")
            return False
    except ValueError:
        return False
        
    vol_url = f"https://api.spotify.com/v1/me/player/volume?volume_percent={val}"
    success = make_spotify_api_request(vol_url, method="PUT")
    if success:
        print(f"Volumen web ajustado al {val}%.")
        return True
    return False

def web_set_shuffle(on_off):
    val = on_off.lower() in ["on", "true", "yes", "1"]
    state = "true" if val else "false"
    shuf_url = f"https://api.spotify.com/v1/me/player/shuffle?state={state}"
    success = make_spotify_api_request(shuf_url, method="PUT")
    if success:
        print(f"Modo aleatorio (Shuffle) web set a {'ON' if val else 'OFF'}.")
        return True
    return False

def web_set_repeat(mode):
    valid_modes = {"none": "off", "track": "track", "playlist": "context"}
    target_mode = valid_modes.get(mode.lower())
    if not target_mode:
        print("El modo de repetición debe ser: none, track, o playlist.")
        return False
        
    rep_url = f"https://api.spotify.com/v1/me/player/repeat?state={target_mode}"
    success = make_spotify_api_request(rep_url, method="PUT")
    if success:
        print(f"Repetición web ajustada a {mode.upper()}.")
        return True
    return False

def web_play_pause():
    url = "https://api.spotify.com/v1/me/player"
    res = make_spotify_api_request(url)
    if not res:
        return False
    if res["is_playing"]:
        action_url = "https://api.spotify.com/v1/me/player/pause"
        msg = "Pausado."
    else:
        action_url = "https://api.spotify.com/v1/me/player/play"
        msg = "Reproduciendo."
        
    if make_spotify_api_request(action_url, method="PUT"):
        print(msg)
        return True
    return False

def web_next():
    url = "https://api.spotify.com/v1/me/player/next"
    if make_spotify_api_request(url, method="POST"):
        print("Siguiente canción (Web API).")
        return True
    return False

def web_prev():
    url = "https://api.spotify.com/v1/me/player/previous"
    if make_spotify_api_request(url, method="POST"):
        print("Canción anterior (Web API).")
        return True
    return False

def create_web_playlist(name, track_queries):
    # 1. Create Playlist
    create_url = "https://api.spotify.com/v1/me/playlists"
    body = {
        "name": name,
        "description": "Playlist creada automáticamente por Antigravity",
        "public": False
    }
    playlist_res = make_spotify_api_request(create_url, method="POST", body=body)
    if not playlist_res or "id" not in playlist_res:
        print("Error: No se pudo crear la playlist en Spotify.")
        return None
    playlist_id = playlist_res["id"]
    playlist_uri = playlist_res["uri"]
    print(f"Playlist '{name}' creada con éxito (ID: {playlist_id}).")
    
    # 2. Search and resolve tracks to URIs
    track_uris = []
    for q in track_queries:
        url_query = urllib.parse.quote(q)
        search_url = f"https://api.spotify.com/v1/search?q={url_query}&type=track&limit=1"
        res = make_spotify_api_request(search_url)
        if res and "tracks" in res and res["tracks"]["items"]:
            track_uri = res["tracks"]["items"][0]["uri"]
            track_name = res["tracks"]["items"][0]["name"]
            artist_name = res["tracks"]["items"][0]["artists"][0]["name"]
            track_uris.append(track_uri)
            print(f"  Añadiendo: '{track_name}' por {artist_name}")
        else:
            print(f"  Advertencia: No se encontró la canción '{q}'")
            
    # 3. Add tracks to playlist
    if track_uris:
        add_url = f"https://api.spotify.com/v1/playlists/{playlist_id}/items"
        add_body = {"uris": track_uris}
        add_res = make_spotify_api_request(add_url, method="POST", body=add_body)
        if add_res:
            print(f"Se añadieron {len(track_uris)} canciones a la playlist.")
        else:
            print("Error al añadir canciones a la playlist.")
    else:
        print("No se encontraron canciones para añadir.")
        
    return playlist_uri

def web_play_context(context_uri):
    play_url = "https://api.spotify.com/v1/me/player/play"
    body = {"context_uri": context_uri}
    success = make_spotify_api_request(play_url, method="PUT", body=body)
    if success:
        print("Reproduciendo la playlist en tu dispositivo activo de Spotify Connect...")
        return True
    else:
        print("Error al iniciar reproducción. Asegúrate de tener Spotify activo en algún dispositivo.")
        return False

def web_populate_80s_playlist(playlist_id=None):
    if not playlist_id:
        url = "https://api.spotify.com/v1/me/player"
        res = make_spotify_api_request(url)
        if res and "context" in res and res["context"] and res["context"]["type"] == "playlist":
            uri = res["context"]["uri"]
            playlist_id = uri.split(":")[-1]
            print(f"Detectando playlist activa desde el reproductor: ID {playlist_id}")
        
    if not playlist_id:
        print("Error: Debes proporcionar el ID de la playlist o tener una playlist activa en reproducción.")
        return False
        
    # 1. Get existing track URIs
    existing_uris = set()
    items_url = f"https://api.spotify.com/v1/playlists/{playlist_id}/items"
    res = make_spotify_api_request(items_url)
    if res and "items" in res:
        for item in res["items"]:
            if item.get("item") and "uri" in item["item"]:
                existing_uris.add(item["item"]["uri"])
    
    print(f"Canciones actuales en la playlist: {len(existing_uris)}")
    
    # 2. Fetch tracks from search using year filter
    fetched_tracks = []
    for offset in range(0, 120, 10):
        search_url = f"https://api.spotify.com/v1/search?q=80s%20year:1980-1989&type=track&limit=10&offset={offset}"
        search_res = make_spotify_api_request(search_url)
        if search_res and "tracks" in search_res and "items" in search_res["tracks"]:
            fetched_tracks.extend(search_res["tracks"]["items"])
            
    # 3. Filter duplicates
    new_uris = []
    new_details = []
    for track in fetched_tracks:
        uri = track["uri"]
        if uri not in existing_uris and uri not in new_uris:
            new_uris.append(uri)
            artist = track["artists"][0]["name"]
            title = track["name"]
            new_details.append(f"{artist} - {title}")
            
    needed = 100 - len(existing_uris)
    if needed <= 0:
        print("La playlist ya tiene 100 o más canciones.")
        return True
        
    uris_to_add = new_uris[:needed]
    details_to_add = new_details[:needed]
    
    print(f"Añadiendo {len(uris_to_add)} canciones para alcanzar exactamente 100.")
    
    # 4. Add in batch
    if uris_to_add:
        add_url = f"https://api.spotify.com/v1/playlists/{playlist_id}/items"
        body = {"uris": uris_to_add}
        add_res = make_spotify_api_request(add_url, method="POST", body=body)
        if add_res:
            print("¡Canciones añadidas con éxito a la playlist!")
            for i, detail in enumerate(details_to_add):
                print(f"  {i+1}. {detail}")
            return True
        else:
            print("Error al añadir canciones a la playlist.")
            return False
    else:
        print("No hay nuevas canciones por añadir.")
        return True


def get_user_top_tracks(limit=20, time_range="medium_term"):
    """Fetches user's top played tracks from Spotify Web API.
    
    time_range options:
      - 'short_term': ~4 weeks
      - 'medium_term': ~6 months (default)
      - 'long_term': calculated over several years
    """
    url = f"https://api.spotify.com/v1/me/top/tracks?limit={limit}&time_range={time_range}"
    res = make_spotify_api_request(url)
    if not res or "items" not in res:
        print("Error al obtener las canciones top del usuario.")
        return []
    
    tracks = []
    for item in res["items"]:
        artist = item["artists"][0]["name"] if item.get("artists") else "Unknown Artist"
        track_info = {
            "name": item["name"],
            "artist": artist,
            "album": item["album"]["name"] if item.get("album") else "",
            "uri": item["uri"]
        }
        tracks.append(track_info)
    return tracks


def get_recommendations(seed_tracks=None, seed_artists=None, seed_genres=None, limit=20):
    """Generates track recommendations based on seed tracks, artists, or genres."""
    params = [f"limit={limit}"]
    if seed_tracks:
        params.append(f"seed_tracks={','.join(seed_tracks[:5])}")
    if seed_artists:
        params.append(f"seed_artists={','.join(seed_artists[:5])}")
    if seed_genres:
        params.append(f"seed_genres={','.join(seed_genres[:5])}")
        
    url = f"https://api.spotify.com/v1/recommendations?{'&'.join(params)}"
    res = make_spotify_api_request(url)
    if not res or "tracks" not in res:
        print("Error al obtener recomendaciones de Spotify.")
        return []
        
    tracks = []
    for item in res["tracks"]:
        artist = item["artists"][0]["name"] if item.get("artists") else "Unknown Artist"
        track_info = {
            "name": item["name"],
            "artist": artist,
            "album": item["album"]["name"] if item.get("album") else "",
            "uri": item["uri"]
        }
        tracks.append(track_info)
    return tracks



