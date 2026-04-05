# Peloton Liked Songs Exporter

Export your liked/hearted songs from Peloton workouts to CSV, and compare against an Apple Music playlist to find songs that didn't sync.

## How it works

Peloton doesn't have a direct "liked songs" endpoint. This script:

1. Authenticates via session cookie (or username/password)
2. Fetches your full workout history
3. Pulls the playlist for each unique class
4. Collects every song where `liked=true`
5. Exports to a deduplicated, sorted CSV

## Setup

```bash
pip install requests
```

## Usage

### Export liked songs

```bash
python3 peloton_liked_songs.py
```

You'll be prompted to choose a login method:

- **Session cookie (recommended):** Open Chrome DevTools on `members.onepeloton.com`, go to Application > Cookies, and copy the `peloton_session_id` value.
- **Username & password:** May fail with HTTP 403 if Peloton enforces additional auth.

Output: `peloton_liked_songs.csv`

### Compare with Apple Music

After exporting, check which songs are missing from an Apple Music playlist:

```bash
python3 peloton_liked_songs.py compare "My Peloton Music.txt"
```

The Apple Music file should be a playlist export from Music.app (File > Library > Export Playlist). The script handles the UTF-16 tab-delimited format automatically.

Output: `missing_from_apple_music.csv`

### Options

```
# Custom output file for export
python3 peloton_liked_songs.py export -o my_songs.csv

# Compare with a specific Peloton CSV
python3 peloton_liked_songs.py compare playlist.txt --peloton-csv my_songs.csv -o missing.csv
```

## CSV format

| Column | Description |
|---|---|
| `title` | Song title |
| `artist` | Artist name(s) |
| `album` | Album name |
| `class_title` | Peloton class where the song was liked |
| `instructor` | Class instructor |
| `workout_date` | Date you took the class |

## Notes

- Uses the unofficial Peloton API -- may break if they change endpoints
- Rate-limited to ~3 requests/second to avoid throttling
- Deduplicates by title + artist (case-insensitive)
- The compare feature uses fuzzy matching (strips remix tags, parentheticals, and punctuation)
