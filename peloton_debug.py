#!/usr/bin/env python3
"""
Peloton Liked Songs Exporter — Debug Version
=============================================
Dumps raw API responses so we can find the right endpoints and keys.
"""

import requests
import csv
import json
import sys
import time
import getpass
from datetime import datetime

BASE_URL = "https://api.onepeloton.com"


class PelotonClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Content-Type": "application/json",
            "Origin": "https://members.onepeloton.com",
            "Referer": "https://members.onepeloton.com/",
            "peloton-platform": "web",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        })
        self.user_id = None

    def login_with_cookie(self, session_id: str) -> bool:
        self.session.cookies.set("peloton_session_id", session_id,
                                 domain=".onepeloton.com")
        try:
            resp = self.session.get(f"{BASE_URL}/api/me")
            if resp.status_code == 200:
                data = resp.json()
                self.user_id = data.get("id")
                username = data.get("username", self.user_id)
                print(f"  ✅ Logged in as: {username}")
                return True
            else:
                print(f"  ❌ Session cookie rejected (HTTP {resp.status_code})")
                return False
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False

    def probe_music_endpoints(self):
        """Try every plausible music endpoint and dump what we get."""
        print("\n" + "=" * 60)
        print("  PROBING MUSIC ENDPOINTS")
        print("=" * 60)

        endpoints = [
            f"/api/user/{self.user_id}/music/favorites",
            f"/api/user/{self.user_id}/music",
            f"/api/user/{self.user_id}/playlist",
            f"/api/user/{self.user_id}/music/tracks",
            f"/api/user/{self.user_id}/liked_songs",
            f"/api/user/{self.user_id}/favorites",
            f"/api/music/favorites",
            f"/api/v2/user/{self.user_id}/music/favorites",
            f"/api/v2/user/{self.user_id}/music",
            f"/api/user/{self.user_id}/music_providers",
        ]

        for path in endpoints:
            try:
                resp = self.session.get(
                    f"{BASE_URL}{path}",
                    params={"limit": 5}
                )
                status = resp.status_code
                marker = "✅" if status == 200 else "❌"
                print(f"\n  {marker} {path}  →  HTTP {status}")
                if status == 200:
                    data = resp.json()
                    # Pretty print, truncated
                    dumped = json.dumps(data, indent=2, default=str)
                    if len(dumped) > 2000:
                        print(dumped[:2000])
                        print("  ... [truncated]")
                    else:
                        print(dumped)
            except Exception as e:
                print(f"\n  ❌ {path}  →  Error: {e}")

    def probe_workout_playlist(self):
        """Grab one workout, fetch its ride details, and dump the playlist structure."""
        print("\n" + "=" * 60)
        print("  PROBING WORKOUT PLAYLIST STRUCTURE")
        print("=" * 60)

        # Get one workout
        print("\n  Fetching most recent workout...")
        resp = self.session.get(
            f"{BASE_URL}/api/user/{self.user_id}/workouts",
            params={"limit": 3, "page": 0, "joins": "ride,ride.instructor",
                    "sort_by": "-created_at"}
        )
        if resp.status_code != 200:
            print(f"  ❌ Failed to fetch workouts: HTTP {resp.status_code}")
            return

        workouts = resp.json().get("data", [])
        if not workouts:
            print("  ❌ No workouts found")
            return

        print(f"  Found {len(workouts)} recent workouts")

        for idx, workout in enumerate(workouts):
            ride = workout.get("ride", {})
            ride_id = ride.get("id") if isinstance(ride, dict) else workout.get("ride_id")
            ride_title = ride.get("title", "Unknown") if isinstance(ride, dict) else "Unknown"
            workout_id = workout.get("id")

            print(f"\n  --- Workout {idx + 1}: {ride_title} ---")
            print(f"  workout_id: {workout_id}")
            print(f"  ride_id: {ride_id}")

            if not ride_id:
                print("  No ride_id, skipping")
                continue

            # Fetch ride details
            print(f"\n  Fetching /api/ride/{ride_id}/details ...")
            resp2 = self.session.get(f"{BASE_URL}/api/ride/{ride_id}/details")
            if resp2.status_code != 200:
                print(f"  ❌ HTTP {resp2.status_code}")
                continue

            details = resp2.json()

            # Show top-level keys
            print(f"  Top-level keys: {list(details.keys())}")

            # Look for playlist
            playlist = details.get("playlist", {})
            if playlist:
                print(f"\n  playlist keys: {list(playlist.keys()) if isinstance(playlist, dict) else type(playlist)}")
                songs = playlist.get("songs", []) if isinstance(playlist, dict) else []
                print(f"  Number of songs: {len(songs)}")

                if songs:
                    # Dump first song fully
                    print(f"\n  FIRST SONG (raw JSON):")
                    print(json.dumps(songs[0], indent=2, default=str))

                    if len(songs) > 1:
                        print(f"\n  SECOND SONG (raw JSON):")
                        print(json.dumps(songs[1], indent=2, default=str))

                    # Check for any liked flags across all songs
                    like_keys = set()
                    for s in songs:
                        for k, v in s.items():
                            if "like" in k.lower() or "fav" in k.lower() or "love" in k.lower() or "heart" in k.lower():
                                like_keys.add(f"{k}={v}")
                    if like_keys:
                        print(f"\n  🔍 Like-related fields found: {like_keys}")
                    else:
                        print(f"\n  ⚠️  No like/fav/love/heart fields found in song data")
                        print(f"  All keys in first song: {list(songs[0].keys())}")
            else:
                print("  ⚠️  No 'playlist' key in ride details")
                # Check if it's nested differently
                ride_data = details.get("ride", {})
                if isinstance(ride_data, dict) and "playlist" in ride_data:
                    print("  Found playlist under details.ride.playlist")
                    pl = ride_data["playlist"]
                    print(f"  Keys: {list(pl.keys()) if isinstance(pl, dict) else type(pl)}")

            # Only need to check a couple
            if idx >= 1:
                break

            time.sleep(0.3)


def main():
    print("=" * 60)
    print("  Peloton Liked Songs — DEBUG MODE")
    print("=" * 60)

    print("\n  Paste your peloton_session_id cookie value")
    print("  (from DevTools → Cookies → members.onepeloton.com)")
    print("")
    session_id = input("  peloton_session_id: ").strip()
    if not session_id:
        print("Session ID required.")
        sys.exit(1)

    client = PelotonClient()

    print("\nValidating session...")
    if not client.login_with_cookie(session_id):
        sys.exit(1)

    # Probe music endpoints
    client.probe_music_endpoints()

    # Probe workout/playlist structure
    client.probe_workout_playlist()

    print("\n" + "=" * 60)
    print("  DEBUG COMPLETE")
    print("=" * 60)
    print("\nPaste the output above back to Claude and I'll fix the script!")


if __name__ == "__main__":
    main()
