#!/usr/bin/env python3
"""
Peloton Liked Songs Exporter
=============================
Exports all your "hearted" / liked songs from Peloton to a CSV file.

Scans your workout history via the unofficial Peloton API, pulls the
playlist for each class, and collects every song where liked=true.

Usage:
    python3 peloton_liked_songs.py

You'll be prompted for your session cookie (from browser DevTools).
Output: peloton_liked_songs.csv

Requirements:
    pip install requests
"""

import requests
import csv
import json
import sys
import time
import getpass
from collections import Counter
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
        """Authenticate using a session cookie from the browser."""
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

    def login_with_credentials(self, username: str, password: str) -> bool:
        """Authenticate with username/password."""
        payload = {
            "username_or_email": username,
            "password": password,
        }
        try:
            resp = self.session.post(f"{BASE_URL}/auth/login", json=payload)
            resp.raise_for_status()
            data = resp.json()
            self.user_id = data.get("user_id")
            session_id = data.get("session_id")
            if session_id:
                self.session.cookies.set("peloton_session_id", session_id)
            print(f"  ✅ Logged in as: {self.user_id}")
            return True
        except requests.exceptions.HTTPError:
            print(f"  ❌ Login failed (HTTP {resp.status_code})")
            if resp.status_code == 403:
                print("  Use the session cookie method instead (option 1).")
            return False
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False

    def get_all_workouts(self) -> list:
        """Fetch all workouts for the authenticated user."""
        workouts = []
        page = 0
        page_size = 100
        total = None

        while True:
            try:
                resp = self.session.get(
                    f"{BASE_URL}/api/user/{self.user_id}/workouts",
                    params={
                        "limit": page_size,
                        "page": page,
                        "joins": "ride,ride.instructor",
                        "sort_by": "-created_at",
                    }
                )
                resp.raise_for_status()
                data = resp.json()

                if total is None:
                    total = data.get("total", 0)
                    print(f"  Total workouts: {total}")

                batch = data.get("data", [])
                if not batch:
                    break

                workouts.extend(batch)
                print(f"  Fetched {len(workouts)}/{total} workouts")

                if len(workouts) >= total:
                    break

                page += 1
                time.sleep(0.3)

            except Exception as e:
                print(f"  Error on page {page}: {e}")
                break

        return workouts

    def get_ride_playlist(self, ride_id: str) -> list:
        """Fetch the playlist for a ride. Returns list of song dicts."""
        try:
            resp = self.session.get(f"{BASE_URL}/api/ride/{ride_id}/details")
            if resp.status_code == 200:
                data = resp.json()
                playlist = data.get("playlist", {})
                return playlist.get("songs", [])
        except:
            pass
        return []

    def scan_for_liked_songs(self, workouts: list) -> list:
        """Scan all workouts and collect liked songs from playlists."""
        liked_songs = []
        seen = set()
        total = len(workouts)
        rides_checked = set()

        for i, workout in enumerate(workouts):
            ride = workout.get("ride", {})
            if not isinstance(ride, dict):
                continue

            ride_id = ride.get("id")
            if not ride_id or ride_id in rides_checked:
                continue
            rides_checked.add(ride_id)

            ride_title = ride.get("title", "Unknown")
            instructor = ""
            if isinstance(ride.get("instructor"), dict):
                instructor = ride["instructor"].get("name", "")

            if (i + 1) % 25 == 0 or i == 0:
                print(f"  [{i + 1}/{total}] {ride_title}")

            songs = self.get_ride_playlist(ride_id)

            for song in songs:
                if not isinstance(song, dict):
                    continue

                # THE KEY FIELD: "liked" (boolean)
                if not song.get("liked", False):
                    continue

                title = song.get("title", "")
                if not title:
                    continue

                # Parse artists (list of dicts with "artist_name")
                artists_list = song.get("artists", [])
                artist = ", ".join(
                    a.get("artist_name", "") for a in artists_list
                    if isinstance(a, dict)
                )

                # Album is a dict with "name"
                album_obj = song.get("album", {})
                album = album_obj.get("name", "") if isinstance(album_obj, dict) else ""

                # Dedup by title + artist
                key = (title.lower(), artist.lower())
                if key in seen:
                    continue
                seen.add(key)

                # Parse workout date
                workout_date = ""
                created_at = workout.get("created_at")
                if created_at:
                    try:
                        workout_date = datetime.fromtimestamp(created_at).strftime("%Y-%m-%d")
                    except:
                        pass

                liked_songs.append({
                    "title": title,
                    "artist": artist,
                    "album": album,
                    "class_title": ride_title,
                    "instructor": instructor,
                    "workout_date": workout_date,
                })
                print(f"    ❤️  {artist} — {title}")

            time.sleep(0.3)

        return liked_songs


def export_csv(songs: list, filename: str):
    """Write songs to a CSV file sorted by artist."""
    fieldnames = ["title", "artist", "album", "class_title", "instructor", "workout_date"]
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for song in sorted(songs, key=lambda s: (s["artist"].lower(), s["title"].lower())):
            writer.writerow(song)
    print(f"\n  ✅ Exported {len(songs)} songs to: {filename}")


def main():
    print("=" * 60)
    print("  Peloton Liked Songs Exporter")
    print("=" * 60)

    client = PelotonClient()

    # Login
    print("\nLogin method:")
    print("  1. Session cookie (recommended)")
    print("  2. Username & password")
    choice = input("\nChoice (1 or 2): ").strip()

    if choice == "2":
        username = input("  Email or username: ").strip()
        password = getpass.getpass("  Password: ")
        if not username or not password:
            print("Credentials required.")
            sys.exit(1)
        print("\nLogging in...")
        if not client.login_with_credentials(username, password):
            sys.exit(1)
    else:
        print("\n  Get your cookie from Chrome DevTools:")
        print("  Application → Cookies → members.onepeloton.com")
        print("  Copy the 'peloton_session_id' value\n")
        session_id = input("  peloton_session_id: ").strip()
        if not session_id:
            print("Session ID required.")
            sys.exit(1)
        print("\nValidating session...")
        if not client.login_with_cookie(session_id):
            sys.exit(1)

    # Fetch workouts
    print("\nFetching workout history...")
    workouts = client.get_all_workouts()
    if not workouts:
        print("No workouts found.")
        sys.exit(1)

    # Scan for liked songs
    print(f"\nScanning {len(workouts)} workouts for liked songs...")
    print("(This takes a while — one API call per unique class)\n")
    liked = client.scan_for_liked_songs(workouts)

    if not liked:
        print("\nNo liked songs found.")
        sys.exit(0)

    # Export
    export_csv(liked, "peloton_liked_songs.csv")

    # Summary
    print(f"\n{'=' * 60}")
    print(f"  {len(liked)} unique liked songs found")
    print(f"{'=' * 60}")

    artists = Counter(s["artist"] for s in liked)
    print("\n  Top artists:")
    for artist, count in artists.most_common(10):
        print(f"    {count:3d}x  {artist}")

    print("")


if __name__ == "__main__":
    main()
