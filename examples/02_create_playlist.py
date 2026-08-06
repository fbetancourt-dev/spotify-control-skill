"""
Example 02: Smart Playlist Creation

Demonstrates how to create a custom playlist and batch populate it
using search queries.
"""

import sys
import os

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import spotify_api_helper as spotify

def main():
    playlist_name = "Deep Focus Engineering Session 🚀"
    tracks = [
        "Hans Zimmer Cornfield Chase",
        "Hans Zimmer Time Inception",
        "Ludwig Goransson Can You Hear The Music",
        "Max Richter On the Nature of Daylight",
        "Tycho A Walk"
    ]

    print(f"Creating playlist: '{playlist_name}'...")
    playlist_uri = spotify.create_web_playlist(playlist_name, tracks)
    
    if playlist_uri:
        print(f"Playlist created successfully: {playlist_uri}")
        print("Initiating playback...")
        spotify.web_play_context(playlist_uri)

if __name__ == "__main__":
    main()
