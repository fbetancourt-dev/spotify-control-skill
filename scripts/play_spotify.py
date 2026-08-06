"""
Spotify Controller CLI & OS Dispatcher (play_spotify.py)

Cross-platform command line controller supporting:
- Linux MPRIS2 D-Bus session communication & PulseAudio/PipeWire volume management.
- macOS AppleScript integration via osascript.
- Windows Win32 media key simulation via ctypes.
- Fallback to Spotify Web API (via spotify_api_helper.py).
"""

import subprocess
import os
import sys
import time
import re
import platform

__version__: str = "1.0.0"

DBUS_ADDR = "unix:path=/run/user/1000/bus"


def run_dbus_cmd(method, arg=None):
    """Executes an MPRIS2 D-Bus command targeting the local Spotify desktop player on Linux.

    Args:
        method (str): MPRIS2 Player method (e.g. 'PlayPause', 'Next', 'Previous').
        arg (list/str, optional): Additional arguments for the D-Bus call.

    Returns:
        tuple: (success_boolean, stdout_str, stderr_str)
    """
    cmd = [
        "dbus-send",
        "--print-reply",
        "--dest=org.mpris.MediaPlayer2.spotify",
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
    """Queries a D-Bus property from org.mpris.MediaPlayer2.Player on Linux.

    Args:
        prop (str): Property name (e.g. 'Metadata', 'PlaybackStatus', 'Volume').

    Returns:
        str: Raw D-Bus output string or None if query failed.
    """
    cmd = [
        "dbus-send",
        "--print-reply",
        "--dest=org.mpris.MediaPlayer2.spotify",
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
    """Checks if the Spotify desktop application process is currently running.

    Returns:
        bool: True if process found, False otherwise.
    """
    try:
        output = subprocess.check_output(["pgrep", "-x", "spotify"])
        pids = [pid.strip() for pid in output.decode().split('\n') if pid.strip()]
        return len(pids) > 0
    except subprocess.CalledProcessError:
        return False


def run_macos_local(arg, query_args=None):
    """Handles local media playback control on macOS using AppleScript (osascript).

    Args:
        arg (str): Command flag or search query.
        query_args (list, optional): Additional query arguments.
    """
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
    """Polls D-Bus session bus until org.mpris.MediaPlayer2.spotify is registered.

    Args:
        timeout (int): Timeout in seconds to wait for D-Bus registration.

    Returns:
        bool: True if registered within timeout, False otherwise.
    """
    env = os.environ.copy()
    env["DBUS_SESSION_BUS_ADDRESS"] = DBUS_ADDR
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            output = subprocess.check_output([
                "dbus-send", "--print-reply", "--dest=org.freedesktop.DBus",
                "/org/freedesktop/DBus", "org.freedesktop.DBus.ListNames"
            ], env=env, text=True)
            if "org.mpris.MediaPlayer2.spotify" in output:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def parse_input(query):
    """Determines whether query is a Spotify URI, HTTP URL, or plain search text.

    Args:
        query (str): Input query string.

    Returns:
        tuple: (uri_or_query_string, is_direct_uri_boolean)
    """
    query = query.strip()
    spotify_uri_pattern = r'^spotify:(track|album|artist|playlist|user:[^:]+:playlist):[a-zA-Z0-9]+$'
    if re.match(spotify_uri_pattern, query):
        return query, True
        
    spotify_url_pattern = r'https?://open\.spotify\.com/(track|album|artist|playlist)/([a-zA-Z0-9]+)'
    match = re.match(spotify_url_pattern, query)
    if match:
        type_ = match.group(1)
        id_ = match.group(2)
        return f"spotify:{type_}:{id_}", True
        
    return query, False


def play_song(search_query):
    """Executes local search and playback via Linux D-Bus or Web API resolution.

    Args:
        search_query (str): Song, artist, or URI query string.

    Returns:
        bool: True if playback initiated, False otherwise.
    """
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
        time.sleep(2)
    else:
        print("Spotify is already active.")
        
    target, is_uri = parse_input(search_query)
    
    if not is_uri:
        try:
            import spotify_api_helper
            creds = spotify_api_helper.load_credentials()
            if creds:
                token = spotify_api_helper.get_access_token()
                if token:
                    search_url = f"https://api.spotify.com/v1/search?q={urllib.parse.quote(target)}&type=track&limit=1"
                    res = spotify_api_helper.make_spotify_api_request(search_url)
                    if res and "tracks" in res and res["tracks"]["items"]:
                        track = res["tracks"]["items"][0]
                        target = track["uri"]
                        is_uri = True
                        print(f"Web API resolved '{search_query}' to direct track: '{track['name']}' by {track['artists'][0]['name']} ({target})")
        except Exception as e:
            print(f"Web API pre-resolution skipped: {e}")

    if is_uri:
        print(f"Navigating to Spotify URI: '{target}'...")
        success, out, err = run_dbus_cmd("OpenUri", [f"string:{target}"])
        if not success:
            print(f"Failed to open URI: {err}")
            return False
            
        print("Waiting for player to sync...")
        time.sleep(1.0)
        
        print("Sending Play command to start playback...")
        success, out, err = run_dbus_cmd("Play")
        if success:
            print("Playback command sent successfully!")
            return True
        else:
            print(f"Error starting playback: {err}")
            return False
    else:
        print(f"No direct URI available. Sending search query to client...")
        return False


def format_time(us):
    """Formats microseconds into MM:SS format."""
    seconds = int(us / 1000000)
    m, s = divmod(seconds, 60)
    return f"{m:02d}:{s:02d}"


def print_info():
    """Queries and formats Linux D-Bus player metadata."""
    if not is_spotify_running():
        print("Spotify is closed.")
        return

    meta_raw = get_dbus_property("Metadata")
    status_raw = get_dbus_property("PlaybackStatus")
    volume_raw = get_dbus_property("Volume")
    shuffle_raw = get_dbus_property("Shuffle")
    repeat_raw = get_dbus_property("LoopStatus")
    pos_raw = get_dbus_property("Position")

    if not meta_raw or not status_raw:
        print("Could not retrieve track info. Is Spotify active?")
        return

    title_match = re.search(r'xesam:title"\s+variant\s+string\s+"([^"]+)"', meta_raw)
    artist_match = re.search(r'xesam:artist"\s+variant\s+array\s+\[\s+string\s+"([^"]+)"', meta_raw)
    album_match = re.search(r'xesam:album"\s+variant\s+string\s+"([^"]+)"', meta_raw)
    length_match = re.search(r'mpris:length"\s+variant\s+uint64\s+(\d+)', meta_raw)
    status_match = re.search(r'string\s+"([^"]+)"', status_raw)
    volume_match = re.search(r'double\s+([\d\.]+)', volume_raw) if volume_raw else None
    shuffle_match = re.search(r'boolean\s+(true|false)', shuffle_raw) if shuffle_raw else None
    repeat_match = re.search(r'string\s+"([^"]+)"', repeat_raw) if repeat_raw else None
    pos_match = re.search(r'int64\s+(\d+)', pos_raw) if pos_raw else None

    title = title_match.group(1) if title_match else "Unknown Title"
    artist = artist_match.group(1) if artist_match else "Unknown Artist"
    album = album_match.group(1) if album_match else "Unknown Album"
    length_us = int(length_match.group(1)) if length_match else 0
    status = status_match.group(1) if status_match else "Unknown"
    volume = int(float(volume_match.group(1)) * 100) if volume_match else 0
    shuffle = "On" if shuffle_match and shuffle_match.group(1) == "true" else "Off"
    repeat = repeat_match.group(1) if repeat_match else "None"
    pos_us = int(pos_match.group(1)) if pos_match else 0

    cur_str = format_time(pos_us)
    dur_str = format_time(length_us)
    rem_str = format_time(max(0, length_us - pos_us))

    progress_ratio = min(max(pos_us / length_us, 0.0), 1.0) if length_us > 0 else 0.0
    bar_length = 20
    pos = int(progress_ratio * bar_length)
    bar = "=" * pos + ">" + "-" * (bar_length - pos - 1) if pos < bar_length else "=" * bar_length

    print(f"\nTitle:   {title}")
    print(f"Artist:  {artist}")
    print(f"Album:   {album}")
    print(f"Status:  {status} (Volume: {volume}%, Shuffle: {shuffle}, Repeat: {repeat})")
    print(f"Time:    {cur_str} [{bar}] {dur_str} (-{rem_str})\n")


def run_windows_local(arg, query_args=None):
    """Simulates Win32 Virtual Key events on Windows for controlling Spotify Desktop.

    Args:
        arg (str): Control argument flag.
        query_args (list, optional): Additional query arguments.
    """
    import ctypes
    user32 = ctypes.windll.user32
    
    VK_MEDIA_NEXT_TRACK = 0xB0
    VK_MEDIA_PREV_TRACK = 0xB1
    VK_MEDIA_PLAY_PAUSE = 0xB3
    KEYEVENTF_KEYUP = 0x0002
    
    def send_key(vk_code):
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)
        
    cmd_map = {
        "--play-pause": VK_MEDIA_PLAY_PAUSE,
        "--next": VK_MEDIA_NEXT_TRACK,
        "--prev": VK_MEDIA_PREV_TRACK,
    }
    
    if arg in cmd_map:
        send_key(cmd_map[arg])
        print(f"Sent Win32 Media Key: {arg}")
    else:
        query = arg if query_args is None else " ".join([arg] + query_args)
        print(f"Windows Local search query: '{query}'. Opening Spotify protocol...")
        os.system(f'start spotify:search:"{query}"')


# CLI Entrypoint Logic
if __name__ == "__main__":
    use_web = True
    
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        
        if arg == "--local":
            use_web = False
            sys.argv.pop(1)
            arg = sys.argv[1] if len(sys.argv) > 1 else ""

        if arg == "--top-tracks":
            import spotify_api_helper
            top = spotify_api_helper.get_user_top_tracks()
            print("\n=== User Top Tracks ===")
            for i, t in enumerate(top):
                print(f"  {i+1}. {t['artist']} - {t['name']} ({t['album']})")
            sys.exit(0)
        elif arg == "--recently-played":
            import spotify_api_helper
            recent = spotify_api_helper.get_recently_played()
            print("\n=== Recently Played Tracks ===")
            for i, t in enumerate(recent):
                print(f"  {i+1}. {t['artist']} - {t['name']} ({t['album']})")
            sys.exit(0)
        elif arg == "--liked-songs":
            import spotify_api_helper
            liked = spotify_api_helper.get_saved_tracks()
            print("\n=== Liked Songs Library ===")
            for i, t in enumerate(liked):
                print(f"  {i+1}. {t['artist']} - {t['name']} ({t['album']})")
            sys.exit(0)
        elif arg == "--audio-features" and len(sys.argv) > 2:
            import spotify_api_helper
            feats = spotify_api_helper.get_audio_features(sys.argv[2])
            print(f"\n=== Audio Features ({sys.argv[2]}) ===")
            print(json.dumps(feats, indent=4))
            sys.exit(0)

        if use_web:
            import spotify_api_helper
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
            elif arg == "--next":
                success, out, err = run_dbus_cmd("Next")
                if success:
                    print("Next track (D-Bus).")
            elif arg == "--prev":
                success, out, err = run_dbus_cmd("Previous")
                if success:
                    print("Previous track (D-Bus).")
            elif arg == "--play-pause":
                success, out, err = run_dbus_cmd("PlayPause")
                if success:
                    print("Play/Pause toggled (D-Bus).")
            else:
                query = " ".join(sys.argv[1:])
                play_song(query)
