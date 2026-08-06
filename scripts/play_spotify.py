import subprocess
import os
import sys
import time
import re

DBUS_ADDR = "unix:path=/run/user/1000/bus"

def run_dbus_cmd(method, arg=None):
    # Base command for MPRIS communication with Spotify
    cmd = [
        "dbus-send",
        "--print-reply",
        f"--dest=org.mpris.MediaPlayer2.spotify",
        "/org/mpris/MediaPlayer2",
        f"org.mpris.MediaPlayer2.Player.{method}"
    ]
    if arg:
        if isinstance(arg, list):
            cmd.extend(arg)
        else:
            cmd.append(arg)
    
    env = os.environ.copy()
    env["DBUS_SESSION_BUS_ADDRESS"] = DBUS_ADDR
    
    try:
        result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def get_dbus_property(prop):
    cmd = [
        "dbus-send",
        "--print-reply",
        f"--dest=org.mpris.MediaPlayer2.spotify",
        "/org/mpris/MediaPlayer2",
        "org.freedesktop.DBus.Properties.Get",
        "string:org.mpris.MediaPlayer2.Player",
        f"string:{prop}"
    ]
    env = os.environ.copy()
    env["DBUS_SESSION_BUS_ADDRESS"] = DBUS_ADDR
    try:
        result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode == 0:
            return result.stdout
        return None
    except Exception:
        return None

def is_spotify_running():
    try:
        output = subprocess.check_output(["pgrep", "-x", "spotify"])
        pids = [pid.strip() for pid in output.decode().split('\n') if pid.strip()]
        return len(pids) > 0
    except subprocess.CalledProcessError:
        return False

def run_macos_local(arg, query_args=None):
    cmd_map = {
        "--play-pause": "playpause",
        "--next": "next track",
        "--prev": "previous track",
    }
    if arg in cmd_map:
        cmd = f'tell application "Spotify" to {cmd_map[arg]}'
        subprocess.run(["osascript", "-e", cmd])
    elif arg == "--info":
        script = 'tell application "Spotify" to return name of current track & " - " & artist of current track'
        res = subprocess.run(["osascript", "-e", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode == 0:
            print(f"Now playing (macOS): {res.stdout.strip()}")
    else:
        query = arg if query_args is None else " ".join([arg] + query_args)
        script = f'tell application "Spotify" to play track "spotify:search:{query}"'
        subprocess.run(["osascript", "-e", script])


def wait_for_dbus_registration(timeout=15):
    # Poll DBus names list until org.mpris.MediaPlayer2.spotify shows up
    env = os.environ.copy()
    env["DBUS_SESSION_BUS_ADDRESS"] = DBUS_ADDR
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            output = subprocess.check_output([
                "dbus-send", "--print-reply", "--dest=org.freedesktop.DBus",
                "/org/freedesktop/DBus", "org.freedesktop.DBus.ListNames"
            ], env=env)
            if "org.mpris.MediaPlayer2.spotify" in output.decode():
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False

def parse_input(query):
    # Check if the query is a Spotify URL
    if "open.spotify.com" in query:
        try:
            path = query.split("open.spotify.com/")[1].split("?")[0]
            parts = path.split("/")
            if len(parts) >= 2:
                media_type = parts[0]
                media_id = parts[1]
                return f"spotify:{media_type}:{media_id}"
        except Exception:
            pass

    # If it is already a URI
    if query.startswith("spotify:"):
        return query

    # Otherwise, perform a search
    return f"spotify:search:{query}"

def play_song(search_query):
    print(f"Checking Spotify status for target: '{search_query}'...")
    
    if not is_spotify_running():
        print("Spotify is closed. Launching Spotify client...")
        env = os.environ.copy()
        if "DISPLAY" not in env:
            env["DISPLAY"] = ":0"
        try:
            subprocess.Popen(
                ["gtk-launch", "spotify.desktop"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
        except Exception:
            spotify_bin = "/snap/bin/spotify" if os.path.exists("/snap/bin/spotify") else "spotify"
            subprocess.Popen(
                [spotify_bin],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
        print("Waiting for Spotify window and D-Bus registration...")
        if not wait_for_dbus_registration():
            print("Error: Spotify did not register on D-Bus in time.")
            return False
        # Give Spotify an extra second to load the UI fully
        time.sleep(2)
    else:
        print("Spotify is already active.")

    # Parse and navigate to the parsed URI using OpenUri
    uri = parse_input(search_query)
    if uri.startswith("spotify:search:"):
        try:
            import spotify_api_helper
            import urllib.parse
            creds = spotify_api_helper.load_credentials()
            if creds:
                query = uri.split("spotify:search:")[1]
                url_query = urllib.parse.quote(query)
                search_url = f"https://api.spotify.com/v1/search?q={url_query}&type=track&limit=1"
                res = spotify_api_helper.make_spotify_api_request(search_url)
                if res and "tracks" in res and res["tracks"]["items"]:
                    track_uri = res["tracks"]["items"][0]["uri"]
                    track_name = res["tracks"]["items"][0]["name"]
                    artist_name = res["tracks"]["items"][0]["artists"][0]["name"]
                    print(f"Web API resolved '{query}' to direct track: '{track_name}' by {artist_name} ({track_uri})")
                    uri = track_uri
        except Exception as e:
            print(f"Note: Could not resolve search query via Web API: {e}")

    print(f"Navigating to Spotify URI: '{uri}'...")
    success, out, err = run_dbus_cmd("OpenUri", f"string:{uri}")
    if not success:
        print(f"Failed to navigate. DBus Error: {err}")
        return False
        
    # Wait for the search results to populate
    print("Waiting for player to sync...")
    time.sleep(4)
    
    # Send Play command
    print("Sending Play command to start playback...")
    success, out, err = run_dbus_cmd("Play")
    if success:
        print("Playback command sent successfully!")
        return True
    else:
        print(f"Failed to send Play command. DBus Error: {err}")
        return False

def format_time(us):
    seconds = int(us / 1000000)
    minutes = seconds // 60
    seconds = seconds % 60
    return f"{minutes:02d}:{seconds:02d}"

def print_info():
    if not is_spotify_running():
        print("Spotify is not running.")
        return
        
    raw_meta = get_dbus_property("Metadata")
    raw_status = get_dbus_property("PlaybackStatus")
    raw_pos = get_dbus_property("Position")
    
    if not raw_meta:
        print("Could not retrieve Spotify metadata. Spotify might be loading.")
        return
        
    title_match = re.search(r"string \"xesam:title\"\s+variant\s+string \"([^\"]+)\"", raw_meta)
    artist_match = re.search(r"string \"xesam:artist\"\s+variant\s+array\s+\[\s+string \"([^\"]+)\"", raw_meta)
    if not artist_match:
        artist_match = re.search(r"string \"xesam:albumArtist\"\s+variant\s+array\s+\[\s+string \"([^\"]+)\"", raw_meta)
    album_match = re.search(r"string \"xesam:album\"\s+variant\s+string \"([^\"]+)\"", raw_meta)
    length_match = re.search(r"string \"mpris:length\"\s+variant\s+uint64 (\d+)", raw_meta)
    
    title = title_match.group(1) if title_match else "Unknown Title"
    artist = artist_match.group(1) if artist_match else "Unknown Artist"
    album = album_match.group(1) if album_match else "Unknown Album"
    length_us = int(length_match.group(1)) if length_match else 0
    
    status = "Stopped"
    if raw_status:
        if "Playing" in raw_status:
            status = "Playing"
        elif "Paused" in raw_status:
            status = "Paused"
            
    pos_us = 0
    if raw_pos:
        pos_match = re.search(r"int64 (\d+)", raw_pos)
        if pos_match:
            pos_us = int(pos_match.group(1))
            
    raw_vol = get_dbus_property("Volume")
    vol_percent = 0
    if raw_vol:
        vol_match = re.search(r"double ([\d\.]+)", raw_vol)
        if vol_match:
            vol_percent = int(float(vol_match.group(1)) * 100)

    raw_shuffle = get_dbus_property("Shuffle")
    shuffle_status = "Off"
    if raw_shuffle and "true" in raw_shuffle:
        shuffle_status = "On"
        
    raw_loop = get_dbus_property("LoopStatus")
    repeat_status = "None"
    if raw_loop:
        loop_match = re.search(r"string \"([^\"]+)\"", raw_loop)
        if loop_match:
            repeat_status = loop_match.group(1)

    print(f"Title:   {title}")
    print(f"Artist:  {artist}")
    print(f"Album:   {album}")
    print(f"Status:  {status} (Volume: {vol_percent}%, Shuffle: {shuffle_status}, Repeat: {repeat_status})")
    
    if length_us > 0:
        pos_str = format_time(pos_us)
        len_str = format_time(length_us)
        remaining_us = max(0, length_us - pos_us)
        rem_str = format_time(remaining_us)
        percent = int((pos_us / length_us) * 20)
        bar = "=" * percent + ">" + "-" * (20 - percent - 1)
        bar = bar[:20]
        print(f"Time:    {pos_str} [{bar}] {len_str} (-{rem_str})")
    else:
        print(f"Time:    {format_time(pos_us)} / Unknown")

def seek_spotify(seconds):
    if not is_spotify_running():
        print("Spotify is not running.")
        return
    us = int(seconds * 1000000)
    success, out, err = run_dbus_cmd("Seek", f"int64:{us}")
    if success:
        print(f"Seeked {seconds} seconds relative to current position.")
    else:
        print(f"Failed to seek. DBus Error: {err}")

def set_position_spotify(seconds):
    if not is_spotify_running():
        print("Spotify is not running.")
        return
        
    raw_meta = get_dbus_property("Metadata")
    if not raw_meta:
        print("Could not retrieve metadata. Cannot determine Track ID.")
        return
        
    trackid_match = re.search(r"string \"mpris:trackid\"\s+variant\s+string \"([^\"]+)\"", raw_meta)
    if not trackid_match:
        print("Could not determine Track ID from metadata.")
        return
        
    trackid = trackid_match.group(1)
    us = int(seconds * 1000000)
    success, out, err = run_dbus_cmd("SetPosition", [f"objpath:{trackid}", f"int64:{us}"])
    if success:
        print(f"Set position to exactly {seconds} seconds ({format_time(us)}).")
    else:
        print(f"Failed to set position. DBus Error: {err}")

def set_volume_spotify(percent):
    if not is_spotify_running():
        print("Spotify is not running.")
        return
        
    try:
        val = float(percent)
        if val < 0 or val > 100:
            print("Error: Volume percentage must be between 0 and 100.")
            return
    except ValueError:
        print("Error: Volume must be a numeric percentage (0-100).")
        return
        
    double_val = val / 100.0
    cmd = [
        "dbus-send",
        "--print-reply",
        f"--dest=org.mpris.MediaPlayer2.spotify",
        "/org/mpris/MediaPlayer2",
        "org.freedesktop.DBus.Properties.Set",
        "string:org.mpris.MediaPlayer2.Player",
        "string:Volume",
        f"variant:double:{double_val}"
    ]
    
    env = os.environ.copy()
    env["DBUS_SESSION_BUS_ADDRESS"] = DBUS_ADDR
    
    try:
        result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode == 0:
            print(f"Volume set to {int(val)}%.")
        else:
            print(f"Failed to set volume. DBus Error: {result.stderr.strip()}")
    except Exception as e:
        print(f"Error setting volume: {e}")

def list_local_audio_devices():
    try:
        result = subprocess.run(["pactl", "list", "sinks"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0:
            print("Could not retrieve audio devices.")
            return
            
        default_sink = ""
        def_res = subprocess.run(["pactl", "get-default-sink"], stdout=subprocess.PIPE, text=True)
        if def_res.returncode == 0:
            default_sink = def_res.stdout.strip()
            
        print("=== Available Local Audio Devices ===")
        sinks = result.stdout.split("Sink #")
        for sink in sinks:
            if not sink.strip():
                continue
                
            idx_match = re.match(r"^(\d+)", sink)
            if not idx_match:
                continue
            idx = idx_match.group(1)
            
            name_match = re.search(r"\bName:\s*([^\n]+)", sink)
            name = name_match.group(1).strip() if name_match else ""
            
            desc_match = re.search(r"\bDescription:\s*([^\n]+)", sink)
            desc = desc_match.group(1).strip() if desc_match else name
            
            active_mark = " (ACTIVE)" if name == default_sink else ""
            print(f"[{idx}] {desc}{active_mark}")
    except Exception as e:
        print(f"Error listing audio devices: {e}")

def set_local_audio_device(sink_id_or_name):
    # Set default system sink
    set_res = subprocess.run(["pactl", "set-default-sink", sink_id_or_name], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if set_res.returncode == 0:
        print(f"Set system default audio output to: {sink_id_or_name}")
    else:
        print(f"Failed to set default sink: {set_res.stderr.strip()}")
        return
        
    # Also, if Spotify is running, let's move its active audio stream immediately!
    if is_spotify_running():
        try:
            inputs_res = subprocess.run(["pactl", "list", "sink-inputs"], stdout=subprocess.PIPE, text=True)
            if inputs_res.returncode == 0:
                input_blocks = inputs_res.stdout.split("\n\n")
                spotify_inputs = []
                for block in input_blocks:
                    if "application.name = \"Spotify\"" in block or "media.name = \"Spotify\"" in block:
                        match = re.search(r"Sink Input #(\d+)", block)
                        if match:
                            spotify_inputs.append(match.group(1))
                            
                for inp in spotify_inputs:
                    move_res = subprocess.run(["pactl", "move-sink-input", inp, sink_id_or_name], stdout=subprocess.PIPE, text=True)
                    if move_res.returncode == 0:
                        print(f"Moved active Spotify stream {inp} to device {sink_id_or_name}.")
        except Exception as e:
            print(f"Warning trying to move Spotify stream: {e}")

def set_shuffle_spotify(on_off):
    if not is_spotify_running():
        print("Spotify is not running.")
        return
    val = on_off.lower() in ["on", "true", "yes", "1"]
    dbus_val = "true" if val else "false"
    
    cmd = [
        "dbus-send",
        "--print-reply",
        f"--dest=org.mpris.MediaPlayer2.spotify",
        "/org/mpris/MediaPlayer2",
        "org.freedesktop.DBus.Properties.Set",
        "string:org.mpris.MediaPlayer2.Player",
        "string:Shuffle",
        f"variant:boolean:{dbus_val}"
    ]
    env = os.environ.copy()
    env["DBUS_SESSION_BUS_ADDRESS"] = DBUS_ADDR
    try:
        result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode == 0:
            print(f"Shuffle set to {'ON' if val else 'OFF'}.")
        else:
            print(f"Failed to set Shuffle. DBus Error: {result.stderr.strip()}")
    except Exception as e:
        print(f"Error setting Shuffle: {e}")

def set_repeat_spotify(mode):
    if not is_spotify_running():
        print("Spotify is not running.")
        return
        
    valid_modes = {"none": "None", "track": "Track", "playlist": "Playlist"}
    target_mode = valid_modes.get(mode.lower())
    if not target_mode:
        print("Error: Repeat mode must be one of: none, track, playlist.")
        return
        
    cmd = [
        "dbus-send",
        "--print-reply",
        f"--dest=org.mpris.MediaPlayer2.spotify",
        "/org/mpris/MediaPlayer2",
        "org.freedesktop.DBus.Properties.Set",
        "string:org.mpris.MediaPlayer2.Player",
        "string:LoopStatus",
        f"variant:string:{target_mode}"
    ]
    env = os.environ.copy()
    env["DBUS_SESSION_BUS_ADDRESS"] = DBUS_ADDR
    try:
        result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode == 0:
            print(f"Repeat mode set to: {target_mode}.")
        else:
            print(f"Failed to set LoopStatus. DBus Error: {result.stderr.strip()}")
    except Exception as e:
        print(f"Error setting Repeat: {e}")

def run_windows_local(arg, query_args=None):
    import ctypes
    
    VK_MEDIA_NEXT_TRACK = 0xB0
    VK_MEDIA_PREV_TRACK = 0xB1
    VK_MEDIA_PLAY_PAUSE = 0xB3
    
    def send_key(vk_code):
        ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk_code, 0, 2, 0)
        
    if arg == "--next":
        send_key(VK_MEDIA_NEXT_TRACK)
        print("Siguiente canción (Windows Local).")
        return True
    elif arg == "--prev":
        send_key(VK_MEDIA_PREV_TRACK)
        print("Canción anterior (Windows Local).")
        return True
    elif arg == "--play-pause":
        send_key(VK_MEDIA_PLAY_PAUSE)
        print("Play/Pause toggled (Windows Local).")
        return True
    elif arg == "--info":
        EnumWindows = ctypes.windll.user32.EnumWindows
        EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.POINTER(ctypes.c_int))
        GetWindowText = ctypes.windll.user32.GetWindowTextW
        GetWindowTextLength = ctypes.windll.user32.GetWindowTextLengthW
        IsWindowVisible = ctypes.windll.user32.IsWindowVisible
        GetClassName = ctypes.windll.user32.GetClassNameW
        
        spotify_title = None
        
        def foreach_window(hwnd, lParam):
            nonlocal spotify_title
            if IsWindowVisible(hwnd):
                buf_len = 256
                class_buf = ctypes.create_unicode_buffer(buf_len)
                GetClassName(hwnd, class_buf, buf_len)
                if class_buf.value == "SpotifyMainWindow":
                    length = GetWindowTextLength(hwnd)
                    buff = ctypes.create_unicode_buffer(length + 1)
                    GetWindowText(hwnd, buff, length + 1)
                    title = buff.value
                    if title != "Spotify":
                        spotify_title = title
                    return False
            return True
            
        EnumWindows(EnumWindowsProc(foreach_window), 0)
        
        if spotify_title:
            parts = spotify_title.split(" - ", 1)
            artist = parts[0] if len(parts) > 1 else "Unknown"
            title = parts[1] if len(parts) > 1 else spotify_title
            print(f"Title:   {title}")
            print(f"Artist:  {artist}")
            print("Status:  Unknown (Windows Local Mode)")
            print("Note:    For full metadata, progress bar, volume and device control, set up the Web API.")
        else:
            print("Spotify Local: Spotify is closed or paused (Window title shows 'Spotify').")
        return True
        
    elif arg in ["--devices", "--set-device", "--volume", "--seek", "--position", "--shuffle", "--repeat"]:
        print("Esta función (volumen/dispositivos/seeks) requiere configurar la Web API oficial de Spotify.")
        print("Por favor, corre: python play_spotify.py --setup-api <CLIENT_ID> <CLIENT_SECRET>")
        return False
        
    else:
        import urllib.parse
        query = arg
        if query_args:
            query = arg + " " + " ".join(query_args)
        encoded = urllib.parse.quote(query)
        try:
            os.startfile(f"spotify:search:{encoded}")
            print(f"Buscando '{query}' en la app de Spotify...")
            return True
        except Exception as e:
            print(f"Error al abrir Spotify: {e}")
            return False

if __name__ == "__main__":
    use_web = (os.name == "nt") or ("--web" in sys.argv)
    
    if "--web" in sys.argv:
        sys.argv.remove("--web")
        
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        
        if arg == "--setup-api" and len(sys.argv) > 3:
            import spotify_api_helper
            spotify_api_helper.save_credentials(sys.argv[2], sys.argv[3])
            sys.exit(0)
        elif arg == "--connect-list":
            import spotify_api_helper
            spotify_api_helper.list_connect_devices()
            sys.exit(0)
        elif arg == "--connect-to" and len(sys.argv) > 2:
            import spotify_api_helper
            spotify_api_helper.transfer_playback(sys.argv[2])
            sys.exit(0)
        elif arg == "--create-playlist" and len(sys.argv) > 3:
            import spotify_api_helper
            playlist_name = sys.argv[2]
            tracks = sys.argv[3:]
            uri = spotify_api_helper.create_web_playlist(playlist_name, tracks)
            if uri:
                spotify_api_helper.web_play_context(uri)
            sys.exit(0)
        elif arg == "--populate-80s":
            import spotify_api_helper
            playlist_id = sys.argv[2] if len(sys.argv) > 2 else None
            spotify_api_helper.web_populate_80s_playlist(playlist_id)
            sys.exit(0)


            
        if use_web:
            import spotify_api_helper
            import platform
            creds = spotify_api_helper.load_credentials()
            
            if creds is None and os.name == "nt":
                run_windows_local(arg, sys.argv[2:])
                sys.exit(0)
            elif creds is None and platform.system() == "Darwin":
                run_macos_local(arg, sys.argv[2:])
                sys.exit(0)
            elif creds is None:
                spotify_api_helper.print_setup_instructions()
                sys.exit(1)
                
            if arg == "--info":
                spotify_api_helper.web_print_info()
            elif arg == "--seek" and len(sys.argv) > 2:
                try:
                    sec = float(sys.argv[2])
                    spotify_api_helper.web_seek(sec)
                except ValueError:
                    print("Error: Seek value must be a number of seconds.")
            elif arg == "--position" and len(sys.argv) > 2:
                try:
                    sec = float(sys.argv[2])
                    spotify_api_helper.web_set_position(sec)
                except ValueError:
                    print("Error: Position value must be a number of seconds.")
            elif arg == "--volume" and len(sys.argv) > 2:
                spotify_api_helper.web_set_volume(sys.argv[2])
            elif arg == "--shuffle" and len(sys.argv) > 2:
                spotify_api_helper.web_set_shuffle(sys.argv[2])
            elif arg == "--repeat" and len(sys.argv) > 2:
                spotify_api_helper.web_set_repeat(sys.argv[2])
            elif arg == "--next":
                spotify_api_helper.web_next()
            elif arg == "--prev":
                spotify_api_helper.web_prev()
            elif arg == "--play-pause":
                spotify_api_helper.web_play_pause()
            elif arg == "--devices":
                spotify_api_helper.list_connect_devices()
            elif arg == "--set-device" and len(sys.argv) > 2:
                spotify_api_helper.transfer_playback(sys.argv[2])
            else:
                query = " ".join(sys.argv[1:])
                spotify_api_helper.web_search_and_play(query)
        else:
            if arg == "--info":
                print_info()
            elif arg == "--seek" and len(sys.argv) > 2:
                try:
                    sec = float(sys.argv[2])
                    seek_spotify(sec)
                except ValueError:
                    print("Error: Seek value must be a number of seconds.")
            elif arg == "--position" and len(sys.argv) > 2:
                try:
                    sec = float(sys.argv[2])
                    set_position_spotify(sec)
                except ValueError:
                    print("Error: Position value must be a number of seconds.")
            elif arg == "--volume" and len(sys.argv) > 2:
                set_volume_spotify(sys.argv[2])
            elif arg == "--devices":
                list_local_audio_devices()
            elif arg == "--set-device" and len(sys.argv) > 2:
                set_local_audio_device(sys.argv[2])
            elif arg == "--shuffle" and len(sys.argv) > 2:
                set_shuffle_spotify(sys.argv[2])
            elif arg == "--repeat" and len(sys.argv) > 2:
                set_repeat_spotify(sys.argv[2])
            elif arg == "--next":
                success, out, err = run_dbus_cmd("Next")
                if success:
                    print("Siguiente canción (D-Bus).")
            elif arg == "--prev":
                success, out, err = run_dbus_cmd("Previous")
                if success:
                    print("Canción anterior (D-Bus).")
            elif arg == "--play-pause":
                success, out, err = run_dbus_cmd("PlayPause")
                if success:
                    print("Play/Pause toggled (D-Bus).")
            else:
                query = " ".join(sys.argv[1:])
                play_song(query)
    else:
        if use_web:
            import spotify_api_helper
            creds = spotify_api_helper.load_credentials()
            if creds is None and os.name == "nt":
                run_windows_local("Cornfield Chase Hans Zimmer")
            elif creds is None:
                spotify_api_helper.print_setup_instructions()
            else:
                spotify_api_helper.web_search_and_play("Cornfield Chase Hans Zimmer")
        else:
            play_song("Cornfield Chase Hans Zimmer")
