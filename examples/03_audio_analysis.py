"""
Example 03: Audio Features Analysis & Recommendations

Demonstrates how to query user top tracks, analyze track audio features
(BPM, energy, valence), and generate algorithmic recommendations.
"""

import sys
import os

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import spotify_api_helper as spotify

def main():
    print("=== 1. Fetching Top Played Tracks ===")
    top_tracks = spotify.get_user_top_tracks(limit=3, time_range="short_term")
    for i, t in enumerate(top_tracks):
        print(f"  {i+1}. {t['artist']} - {t['name']}")

    if top_tracks:
        seed_uri = top_tracks[0]["uri"]
        print(f"\n=== 2. Audio Features Analysis ({seed_uri}) ===")
        features = spotify.get_audio_features(seed_uri)
        if features:
            print(f"  BPM (Tempo):     {features['bpm']}")
            print(f"  Energy (0-1):    {features['energy']}")
            print(f"  Valence (0-1):   {features['valence']}")
            print(f"  Instrumental:    {features['instrumentalness']}")

        print(f"\n=== 3. Algorithmic Recommendations Based on Seed Track ===")
        recs = spotify.get_recommendations(seed_tracks=[seed_uri], limit=5)
        for i, r in enumerate(recs):
            print(f"  {i+1}. {r['artist']} - {r['name']}")

if __name__ == "__main__":
    main()
