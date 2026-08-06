"""
Example 01: Quickstart & Playback Control

Demonstrates how to search for tracks, list active Connect devices,
transfer playback, and control audio volume.
"""

import sys
import os

# Add scripts directory to module search path
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import spotify_api_helper as spotify

def main():
    print("=== 1. Checking Spotify API Authentication ===")
    token = spotify.get_access_token()
    if not token:
        print("Authentication required. Please setup credentials.")
        return

    print("\n=== 2. Discovering Active Wi-Fi Connect Devices ===")
    devices = spotify.list_connect_devices()

    print("\n=== 3. Search and Play Track ===")
    query = "Cornfield Chase Hans Zimmer"
    success = spotify.web_search_and_play(query)
    if success:
        print(f"Now playing: {query}")

if __name__ == "__main__":
    main()
