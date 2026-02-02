from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sqlite3
import os
from werkzeug.utils import secure_filename
import json
from datetime import datetime
from player_logic import MusicPlayer
from flask import send_file
from flask import request, jsonify, redirect
import yt_dlp
from flask import send_from_directory



app = Flask(__name__)
CORS(app)  # Enable CORS for frontend communication

player = MusicPlayer()


player.add_song("Song 1")
player.add_song("Song 2")
player.add_song("Song 3")



@app.route('/api/online-search', methods=['GET'])
def online_search():
    query = request.args.get('q')

    if not query:
        return jsonify({"error": "song name required"}), 400

    # Abhi test mode
    return jsonify({
        "source": "online",
        "title": query,
        "stream_url": "http://localhost:5000/api/stream-test"
    })

# ===== SIMPLE PLAYER API (FOR FRONTEND) =====

@app.route('/current', methods=['GET'])
def current_song():
    if not player.current:
        return jsonify({"song": None, "audio_url": None})

    conn = get_db_connection()
    song = conn.execute(
        'SELECT id, name, filename FROM songs WHERE name = ?',
        (player.current.name,)
    ).fetchone()
    conn.close()

    if not song:
        # Return mock audio URL for songs added without upload
        return jsonify({
            "id": None,
            "song": player.current.name,
            "audio_url": None
        })

    audio_url = f"http://127.0.0.1:5000/uploads/{song['filename']}"
    return jsonify({
        "id": song["id"],
        "song": song["name"],
        "audio_url": audio_url
    })


@app.route('/next', methods=['POST'])
def next_song():
    player.next_song()
    if player.current:
        conn = get_db_connection()
        song = conn.execute(
            'SELECT id, name, filename FROM songs WHERE name = ?',
            (player.current.name,)
        ).fetchone()
        conn.close()
        
        audio_url = None
        if song:
            audio_url = f"http://127.0.0.1:5000/uploads/{song['filename']}"
        
        return jsonify({
            "song": player.current.name,
            "audio_url": audio_url
        })
    return jsonify({"song": None, "audio_url": None})


@app.route('/previous', methods=['POST'])
def previous_song():
    player.previous_song()
    if player.current:
        conn = get_db_connection()
        song = conn.execute(
            'SELECT id, name, filename FROM songs WHERE name = ?',
            (player.current.name,)
        ).fetchone()
        conn.close()
        
        audio_url = None
        if song:
            audio_url = f"http://127.0.0.1:5000/uploads/{song['filename']}"
        
        return jsonify({
            "song": player.current.name,
            "audio_url": audio_url
        })
    return jsonify({"song": None, "audio_url": None})


@app.route('/add_song', methods=['POST'])
def add_song():
    data = request.get_json()
    name = data.get("name")
    if not name:
        return jsonify({"error": "song name required"}), 400

    player.add_song(name)
    return jsonify({
        "message": "song added",
        "song": name,
        "audio_url": None
    })


@app.route('/search', methods=['POST'])
def search_song():
    data = request.get_json()
    name = data.get("name")
    if not name:
        return jsonify({"error": "song name required"}), 400

    found = player.search_song(name)
    if found:
        conn = get_db_connection()
        song = conn.execute(
            'SELECT id, name, filename FROM songs WHERE name = ?',
            (player.current.name,)
        ).fetchone()
        conn.close()
        
        audio_url = None
        if song:
            audio_url = f"http://127.0.0.1:5000/uploads/{song['filename']}"
        
        return jsonify({
            "song": player.current.name,
            "audio_url": audio_url
        })

    return jsonify({"error": "song not found"}), 404


# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'mp3', 'wav', 'ogg', 'm4a'}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500 MB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Create necessary folders
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Database setup
def init_db():
    conn = sqlite3.connect('music_player.db')
    c = conn.cursor()
    
    # Songs table
    c.execute('''CREATE TABLE IF NOT EXISTS songs
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  filename TEXT NOT NULL,
                  duration INTEGER,
                  uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Playlists table
    c.execute('''CREATE TABLE IF NOT EXISTS playlists
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  description TEXT,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Playlist songs (many-to-many relationship)
    c.execute('''CREATE TABLE IF NOT EXISTS playlist_songs
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  playlist_id INTEGER,
                  song_id INTEGER,
                  position INTEGER,
                  FOREIGN KEY (playlist_id) REFERENCES playlists(id),
                  FOREIGN KEY (song_id) REFERENCES songs(id))''')
    
    conn.commit()
    conn.close()

# Helper functions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db_connection():
    conn = sqlite3.connect('music_player.db')
    conn.row_factory = sqlite3.Row
    return conn

# API Routes

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'message': 'Amazing\'s Player Backend is running!'})


@app.route('/api/search')
def search():
    query = request.args.get('q')
    if not query:
        return jsonify({"error": "query required"}), 400

    ydl_opts = {
        "quiet": True,
        "skip_download": True,
        "extract_flat": True,
    }

    results = []

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(
            f"ytsearch10:{query} audio",
            download=False
        )

        for v in info["entries"]:
            if v and v.get("id"):
                results.append({
                    "id": v["id"],
                    "title": v["title"]
                })

    return jsonify(results)


# SONG MANAGEMENT

@app.route('/api/songs', methods=['GET'])
def get_songs():
    """Get all songs"""
    conn = get_db_connection()
    songs = conn.execute('SELECT * FROM songs ORDER BY uploaded_at DESC').fetchall()
    conn.close()
    
    return jsonify([dict(song) for song in songs])


@app.route('/api/songs/<int:song_id>', methods=['GET'])
def get_song_by_id(song_id):
    """Get a specific song"""
    conn = get_db_connection()
    song = conn.execute('SELECT * FROM songs WHERE id = ?', (song_id,)).fetchone()
    conn.close()
    
    if song is None:
        return jsonify({'error': 'Song not found'}), 404
    
    return jsonify(dict(song))

@app.route('/api/songs/upload', methods=['POST'])
def upload_song():
    """Upload a new song"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    song_name = request.form.get('name', '')
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'File type not allowed'}), 400
    
    # Secure the filename
    filename = secure_filename(file.filename)
    
    # Add timestamp to avoid conflicts
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{timestamp}_{filename}"
    
    # Save file
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    # Use provided name or filename
    if not song_name:
        song_name = file.filename.rsplit('.', 1)[0]
    
    # Save to database
    conn = get_db_connection()
    cursor = conn.execute(
        'INSERT INTO songs (name, filename) VALUES (?, ?)',
        (song_name, filename)
    )
    song_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Song uploaded successfully',
        'song_id': song_id,
        'filename': filename,
        'name': song_name
    }), 201

@app.route('/api/songs/<int:song_id>', methods=['DELETE'])
def delete_song(song_id):
    """Delete a song"""
    conn = get_db_connection()
    song = conn.execute('SELECT * FROM songs WHERE id = ?', (song_id,)).fetchone()
    
    if song is None:
        conn.close()
        return jsonify({'error': 'Song not found'}), 404
    
    # Delete file
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], song['filename'])
    if os.path.exists(filepath):
        os.remove(filepath)
    
    # Delete from database
    conn.execute('DELETE FROM songs WHERE id = ?', (song_id,))
    conn.execute('DELETE FROM playlist_songs WHERE song_id = ?', (song_id,))
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'Song deleted successfully'})

@app.route('/api/songs/stream/<int:song_id>', methods=['GET'])
def stream_song(song_id):
    """Stream a song file"""
    conn = get_db_connection()
    song = conn.execute('SELECT * FROM songs WHERE id = ?', (song_id,)).fetchone()
    conn.close()
    
    if song is None:
        return jsonify({'error': 'Song not found'}), 404
    
    return send_from_directory(app.config['UPLOAD_FOLDER'], song['filename'])

# PLAYLIST MANAGEMENT

@app.route('/api/playlists', methods=['GET'])
def get_playlists():
    """Get all playlists"""
    conn = get_db_connection()
    playlists = conn.execute('SELECT * FROM playlists ORDER BY created_at DESC').fetchall()
    
    result = []
    for playlist in playlists:
        songs = conn.execute('''
            SELECT s.* FROM songs s
            JOIN playlist_songs ps ON s.id = ps.song_id
            WHERE ps.playlist_id = ?
            ORDER BY ps.position
        ''', (playlist['id'],)).fetchall()
        
        result.append({
            **dict(playlist),
            'songs': [dict(song) for song in songs],
            'song_count': len(songs)
        })
    
    conn.close()
    return jsonify(result)

@app.route('/api/playlists', methods=['POST'])
def create_playlist():
    """Create a new playlist"""
    data = request.get_json()
    name = data.get('name')
    description = data.get('description', '')
    
    if not name:
        return jsonify({'error': 'Playlist name is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.execute(
        'INSERT INTO playlists (name, description) VALUES (?, ?)',
        (name, description)
    )
    playlist_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Playlist created successfully',
        'playlist_id': playlist_id,
        'name': name
    }), 201

@app.route('/api/playlists/<int:playlist_id>', methods=['GET'])
def get_playlist(playlist_id):
    """Get a specific playlist with its songs"""
    conn = get_db_connection()
    playlist = conn.execute('SELECT * FROM playlists WHERE id = ?', (playlist_id,)).fetchone()
    
    if playlist is None:
        conn.close()
        return jsonify({'error': 'Playlist not found'}), 404
    
    songs = conn.execute('''
        SELECT s.* FROM songs s
        JOIN playlist_songs ps ON s.id = ps.song_id
        WHERE ps.playlist_id = ?
        ORDER BY ps.position
    ''', (playlist_id,)).fetchall()
    
    conn.close()
    
    return jsonify({
        **dict(playlist),
        'songs': [dict(song) for song in songs]
    })

@app.route('/api/playlists/<int:playlist_id>/songs', methods=['POST'])
def add_song_to_playlist(playlist_id):
    """Add a song to a playlist"""
    data = request.get_json()
    song_id = data.get('song_id')
    
    if not song_id:
        return jsonify({'error': 'song_id is required'}), 400
    
    conn = get_db_connection()
    
    # Check if playlist exists
    playlist = conn.execute('SELECT * FROM playlists WHERE id = ?', (playlist_id,)).fetchone()
    if playlist is None:
        conn.close()
        return jsonify({'error': 'Playlist not found'}), 404
    
    # Check if song exists
    song = conn.execute('SELECT * FROM songs WHERE id = ?', (song_id,)).fetchone()
    if song is None:
        conn.close()
        return jsonify({'error': 'Song not found'}), 404
    
    # Get current max position
    max_pos = conn.execute(
        'SELECT MAX(position) as max_pos FROM playlist_songs WHERE playlist_id = ?',
        (playlist_id,)
    ).fetchone()
    
    position = (max_pos['max_pos'] or 0) + 1
    
    # Add song to playlist
    conn.execute(
        'INSERT INTO playlist_songs (playlist_id, song_id, position) VALUES (?, ?, ?)',
        (playlist_id, song_id, position)
    )
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'Song added to playlist successfully'})

@app.route('/api/playlists/<int:playlist_id>/songs/<int:song_id>', methods=['DELETE'])
def remove_song_from_playlist(playlist_id, song_id):
    """Remove a song from a playlist"""
    conn = get_db_connection()
    
    result = conn.execute(
        'DELETE FROM playlist_songs WHERE playlist_id = ? AND song_id = ?',
        (playlist_id, song_id)
    )
    
    conn.commit()
    conn.close()
    
    if result.rowcount == 0:
        return jsonify({'error': 'Song not found in playlist'}), 404
    
    return jsonify({'message': 'Song removed from playlist successfully'})

@app.route('/api/playlists/<int:playlist_id>', methods=['DELETE'])
def delete_playlist(playlist_id):
    """Delete a playlist"""
    conn = get_db_connection()
    
    playlist = conn.execute('SELECT * FROM playlists WHERE id = ?', (playlist_id,)).fetchone()
    if playlist is None:
        conn.close()
        return jsonify({'error': 'Playlist not found'}), 404
    
    conn.execute('DELETE FROM playlist_songs WHERE playlist_id = ?', (playlist_id,))
    conn.execute('DELETE FROM playlists WHERE id = ?', (playlist_id,))
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'Playlist deleted successfully'})

@app.route('/')
def home():
    return "Music Player Backend is running 🚀"

@app.route('/api/stream-test')
def stream_test():
   path = os.path.join('uploads', 'test.mp3')

   if not os.path.exists(path):
        return jsonify({"error": "test.mp3 not found in uploads folder"}), 404

   return send_file(path, mimetype="audio/mpeg")


@app.route('/api/stream/<video_id>')
def stream(video_id):
    ydl_opts = {
        "format": "bestaudio/best",
        "quiet": True,
        "noplaylist": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(
                f"https://www.youtube.com/watch?v={video_id}",
                download=False
            )
            return redirect(info["url"])

    except Exception as e:
        return jsonify({
            "error": "stream_failed",
            "message": str(e)
        }), 500
@app.route('/api/play')
def play():
    query = request.args.get('q')
    if not query:
        return jsonify({"error": "query required"}), 400

    ydl_opts = {
        "quiet": True,
        "skip_download": True,
        "extract_flat": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        search = ydl.extract_info(
            f"ytsearch10:{query} audio",
            download=False
        )

    for v in search["entries"]:
        try:
            with yt_dlp.YoutubeDL({
                "format": "bestaudio/best",
                "quiet": True
            }) as ydl:
                info = ydl.extract_info(
                    f"https://www.youtube.com/watch?v={v['id']}",
                    download=False
                )
                return redirect(info["url"])

        except:
            continue

    return jsonify({"error": "no playable audio found"}), 404

@app.route('/uploads/<filename>')
def serve_song(filename):
    return send_from_directory('uploads', filename)





# Initialize database when app starts
init_db()

if __name__ == '__main__':
    init_db()
    print("🎵 Amazing's Player Backend Starting...")
    print("📁 Upload folder:", UPLOAD_FOLDER)
    print("🗄️  Database: music_player.db")
    print("🚀 Server running on http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)
