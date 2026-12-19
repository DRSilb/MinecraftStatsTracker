import base64
import datetime
import hashlib
import json
import os
import re
import requests
from flask import Flask, Response, abort, jsonify, render_template, request, url_for
from flask_cors import CORS
import logging
import time # Import the time module for adding delays

import deaths
import progress
import stat_display as display

# --- Basic Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

app = Flask(__name__)
CORS(app)

# --- Path Configuration ---
project_folder = '/home/drs/MinecraftStatsTracker'
logging.info(f"Using project folder path: {project_folder}")
DATA_DIR = os.path.join(project_folder, 'data')
logging.info(f"Constructed DATA_DIR path is: {DATA_DIR}")
ALL_ADVANCEMENTS_FILE_PATH = os.path.join(DATA_DIR, 'all_advancements.json')
# One line holding the key. Listed in .gitignore; never commit it.
OPENXBL_KEY_FILE_PATH = os.path.join(project_folder, 'openxbl_key.txt')
# Dated copies of the stats, from tools/save_daily_stats.py.
HISTORY_DIR = os.path.join(project_folder, 'history')
# Death messages from the server's logs, from tools/save_deaths.py.
DEATHS_FILE_PATH = os.path.join(HISTORY_DIR, 'deaths.json')
LAST_UPDATE_FILE_PATH = os.path.join(project_folder, 'last_update.log')


# --- Helper Functions ---

def is_uuid(id_string):
    """Checks if a string is a valid UUID."""
    if not isinstance(id_string, str):
        return False
    uuid_pattern = re.compile(r'^[0-9a-f]{8}-([0-9a-f]{4}-){3}[0-9a-f]{12}$', re.IGNORECASE)
    return bool(uuid_pattern.match(id_string))

def get_player_type(player_id):
    """Determines if a player ID is Java (UUID) or Bedrock."""
    # Bedrock UUIDs from servers often have this specific prefix.
    if isinstance(player_id, str) and player_id.startswith("00000000-0000-0000-"):
        return "bedrock"
    # Otherwise, if it's a valid UUID, it's a Java player.
    if is_uuid(player_id):
        return "java"
    return "unknown"

def convert_bedrock_uuid_to_xuid(hex_string):
    """
    Converts the special Bedrock UUID format to a decimal XUID.
    Logic is based on the provided xuid.py script.
    """
    try:
        parts = hex_string.split('-')
        if len(parts) != 5:
            logging.warning(f"Invalid Bedrock UUID format for conversion: {hex_string}")
            return None
        # The XUID is the last two parts of the UUID converted from hex to decimal.
        relevant_hex = parts[-2] + parts[-1]
        decimal_value = int(relevant_hex, 16)
        return str(decimal_value)
    except (ValueError, IndexError) as e:
        logging.error(f"Could not convert Bedrock UUID {hex_string} to XUID: {e}")
        return None

def load_openxbl_key():
    try:
        with open(OPENXBL_KEY_FILE_PATH, encoding='utf-8') as f:
            return f.read().strip() or None
    except OSError:
        return None

def fetch_bedrock_gamertag(xuid):
    """Fetches a Bedrock player's gamertag from the OpenXBL API."""
    if not xuid:
        return None
    
    api_key = load_openxbl_key()
    if not api_key:
        logging.warning(f"No OpenXBL key in {OPENXBL_KEY_FILE_PATH}, so Bedrock players show as IDs.")
        return None
    headers = {
        "X-Authorization": api_key,
        "Accept": "application/json",
    }
    
    # --- FIX: Use the /account/ endpoint instead of /player/ ---
    api_url = f"https://xbl.io/api/v2/account/{xuid}"
    
    try:
        response = requests.get(api_url, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            profile_users = data.get('profileUsers')
            if profile_users:
                for setting in profile_users[0].get('settings', []):
                    if setting.get('id') == 'Gamertag':
                        return setting.get('value')
            logging.warning(f"Gamertag not found in API response for XUID {xuid}")
        else:
            logging.warning(f"OpenXBL API returned status {response.status_code} for XUID {xuid}. Response: {response.text}")
    except requests.exceptions.RequestException as e:
        logging.error(f"A network error occurred while fetching gamertag for XUID {xuid}: {e}")
    
    return None

def skin_url(profile):
    """Finds the current skin image in a Mojang profile, or None."""
    for prop in profile.get('properties', []):
        if prop.get('name') == 'textures':
            try:
                textures = json.loads(base64.b64decode(prop['value']))['textures']
                url = textures['SKIN']['url']
            except (KeyError, TypeError, ValueError):
                return None
            # This ends up in a style attribute, so accept only the exact form Mojang uses.
            if re.fullmatch(r'https?://textures\.minecraft\.net/texture/[0-9a-f]+', url):
                return url.replace('http://', 'https://', 1)
    return None

def fetch_java_profile(uuid):
    """Fetches a Java player's username and skin URL from the Mojang API."""
    clean_uuid = uuid.strip().rstrip('_')
    if not is_uuid(clean_uuid):
        return uuid, None
    
    formatted_uuid = clean_uuid.replace('-', '')
    api_url = f"https://sessionserver.mojang.com/session/minecraft/profile/{formatted_uuid}"
    
    # --- FIX: Mojang requires a User-Agent ---
    headers = {
        'User-Agent': 'MinecraftStatsTracker/1.0 (Fairfield University Project)'
    }
    
    try:
        # Add a tiny 0.5s sleep here if you have a lot of players to avoid 429 errors
        time.sleep(0.5) 
        
        response = requests.get(api_url, headers=headers, timeout=10)
        
        if response.status_code == 200 and response.text:
            profile = response.json()
            return profile.get('name', clean_uuid), skin_url(profile)
        
        # If we get a 429 (Rate Limit), log it so you know why names are missing
        if response.status_code == 429:
            logging.warning(f"Mojang Rate Limit hit for {formatted_uuid}. Using UUID instead.")
            
        return clean_uuid, None
    except Exception as e:
        logging.error(f"Error fetching username for {formatted_uuid}: {e}")
        return clean_uuid, None

def load_json_file(file_path):
    """Safely loads a JSON file."""
    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        return None
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, Exception) as e:
        logging.error(f"Error loading {file_path}: {e}")
        return None

def process_player_files_from_dirs(stats_dir, advancements_dir):
    """
    Loads, processes, and merges player data, now handling both Java and Bedrock IDs.
    """
    raw_player_files = {}
    logging.info(f"Processing data from stats_dir: '{stats_dir}' and advancements_dir: '{advancements_dir}'")

    # Aggregate files from both directories
    for directory in [stats_dir, advancements_dir]:
        if os.path.isdir(directory):
            for filename in os.listdir(directory):
                if filename.endswith('.json'):
                    player_id = filename[:-5]
                    if player_id not in raw_player_files:
                        raw_player_files[player_id] = {}
                    
                    data_type = 'stats_data' if 'stats' in directory else 'advancements_data'
                    raw_player_files[player_id][data_type] = load_json_file(os.path.join(directory, filename))
        else:
            logging.warning(f"Directory not found: {directory}")

    # Process players in batches
    processed_data = {}
    player_ids_to_process = list(raw_player_files.keys())
    batch_size = 8
    
    for i in range(0, len(player_ids_to_process), batch_size):
        batch = player_ids_to_process[i:i + batch_size]
        logging.info(f"Processing batch {i//batch_size + 1}: {batch}")
        
        for p_id in batch:
            data_dict = raw_player_files[p_id]
            if not data_dict.get('stats_data') and not data_dict.get('advancements_data'):
                continue

            player_type = get_player_type(p_id)
            username = p_id # Default username is the ID itself
            skin = None

            if player_type == 'java':
                username, skin = fetch_java_profile(p_id)
            elif player_type == 'bedrock':
                xuid = convert_bedrock_uuid_to_xuid(p_id)
                if xuid:
                    gamertag = fetch_bedrock_gamertag(xuid)
                    if gamertag:
                        username = gamertag
            
            processed_data[p_id] = {
                "id": p_id,
                "username": username,
                "display_name": username,
                "type": player_type,
                "skin": skin,
                "stats_data": data_dict.get("stats_data"),
                "advancements_data": data_dict.get("advancements_data"),
                "has_stats": data_dict.get("stats_data") is not None,
                "has_advancements": data_dict.get("advancements_data") is not None,
            }
        
        if i + batch_size < len(player_ids_to_process):
            logging.info("")

    logging.info(f"Finished processing. {len(processed_data)} unique players found.")
    return processed_data


# --- Global Data Stores ---
PLAYER_FILES_DATA = {}
ALL_ADVANCEMENTS_DATA = []
HISTORY = {'dates': [], 'first': {}, 'changes': {}}
DEATHS = []

def load_all_data():
    """Loads all data from the server's predefined directories on startup."""
    global PLAYER_FILES_DATA, ALL_ADVANCEMENTS_DATA, HISTORY, DEATHS
    logging.info("--- Starting Server Data Loading ---")
    
    stats_dir = os.path.join(DATA_DIR, 'stats')
    advancements_dir = os.path.join(DATA_DIR, 'advancements')

    if not os.path.isdir(stats_dir):
        logging.error(f"FATAL: Stats directory not found at '{stats_dir}'.")
    if not os.path.isdir(advancements_dir):
        logging.error(f"FATAL: Advancements directory not found at '{advancements_dir}'.")

    ALL_ADVANCEMENTS_DATA = load_json_file(ALL_ADVANCEMENTS_FILE_PATH) or []
    if not ALL_ADVANCEMENTS_DATA:
        logging.warning(f"Advancement master list ('all_advancements.json') is empty or failed to load from '{ALL_ADVANCEMENTS_FILE_PATH}'.")
    else:
        logging.info(f"Successfully loaded {len(ALL_ADVANCEMENTS_DATA)} advancement definitions.")
        
    PLAYER_FILES_DATA = process_player_files_from_dirs(stats_dir, advancements_dir)
    HISTORY = progress.load(HISTORY_DIR, list(PLAYER_FILES_DATA.values()), datetime.date.today())
    logging.info(f"Loaded {len(HISTORY['dates'])} dates of history.")
    DEATHS = deaths.load(DEATHS_FILE_PATH, list(PLAYER_FILES_DATA.values()))
    progress.add_deaths(HISTORY, DEATHS)
    logging.info(f"Loaded {len(DEATHS)} deaths.")
    logging.info(f"--- Server Data Loading Complete. {len(PLAYER_FILES_DATA)} unique players processed. ---")


# --- Pages ---
SITE_URL = 'https://minecraftstatstracker.com'
MAP_URL = 'https://map.minecraftstatstracker.com/'
# One world's file lists everyone online; players in other worlds are marked "foreign".
ONLINE_URL = MAP_URL + 'maps/world/live/players.json'
ONLINE_CACHE_SECONDS = 20
online_cache = {'until': 0, 'players': []}

def online_players():
    """Who BlueMap says is on the server. Empty if the map can't be reached."""
    if time.monotonic() >= online_cache['until']:
        found = []
        try:
            response = requests.get(ONLINE_URL, timeout=3)
            response.raise_for_status()
            found = [{'uuid': str(p['uuid']), 'name': str(p['name'])} for p in response.json()['players']]
        except (requests.exceptions.RequestException, ValueError, KeyError, TypeError) as e:
            logging.warning(f"Could not read who is online from the map: {e}")
        online_cache.update(until=time.monotonic() + ONLINE_CACHE_SECONDS, players=found)
    return online_cache['players']

def last_seen():
    """{player ID: time}. The game saves a player's stats as they play and when they leave,
    and the sync keeps those file times."""
    seen = {}
    for player_id in PLAYER_FILES_DATA:
        try:
            seen[player_id] = os.path.getmtime(os.path.join(DATA_DIR, 'stats', f'{player_id}.json'))
        except OSError:
            pass
    return seen


def versioned(filename):
    """A static file's URL with its content hash, so caches never pair a new page with old CSS."""
    with open(os.path.join(app.static_folder, filename), 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:10]
    return f'/static/{filename}?v={digest}'

# Worked out once per worker; the reload after each sync picks up changed files.
ASSETS = {name: versioned(name) for name in ('css/output.css', 'js/site.js', 'preview.jpg')}

def last_synced():
    """The UTC timestamp update_and_restart.sh writes after each sync, if there is one."""
    try:
        with open(LAST_UPDATE_FILE_PATH, encoding='utf-8') as f:
            return f.read().strip() or None
    except OSError:
        return None

@app.context_processor
def template_helpers():
    return {
        'display': display,
        'assets': ASSETS,
        'site_url': SITE_URL,
        'map_url': MAP_URL,
        'synced': last_synced(),
        'skins': {p['id']: p['skin'] for p in PLAYER_FILES_DATA.values()},
        'all_players': sorted(PLAYER_FILES_DATA.values(), key=lambda p: p['display_name'].lower()),
    }

@app.route('/')
def index():
    sort = request.args.get('sort')
    if sort not in display.COLUMN_KEYS:
        sort = 'hours'
    ascending = request.args.get('dir') == 'asc'
    players = list(PLAYER_FILES_DATA.values())
    rows = display.standings(players, ALL_ADVANCEMENTS_DATA, sort, ascending)
    return render_template(
        'standings.html', rows=rows, sort=sort, ascending=ascending,
        totals=display.server_totals(rows), records=display.records(players),
        random_stat=display.random_stat(players), rivalries=deaths.rivalries(DEATHS, players),
        presence=display.presence(players, [], last_seen(), time.time()),
        advancement_count=len(ALL_ADVANCEMENTS_DATA),
    )

@app.route('/online')
def online():
    """The who's-online strip. The standings fetch it after loading, so a slow map never holds them up."""
    players = list(PLAYER_FILES_DATA.values())
    return render_template(
        '_presence.html', presence=display.presence(players, online_players(), last_seen(), time.time()))

@app.route('/player/<player_id>')
def player_page(player_id):
    if player_id not in PLAYER_FILES_DATA:
        abort(404)
    sheet = display.player_sheet(
        PLAYER_FILES_DATA[player_id], list(PLAYER_FILES_DATA.values()), ALL_ADVANCEMENTS_DATA, DEATHS)
    charts = progress.player_charts(HISTORY, PLAYER_FILES_DATA[player_id])
    return render_template(
        'player.html', sheet=sheet, player_count=len(PLAYER_FILES_DATA),
        charts=charts, chart_table=progress.chart_columns(charts))

@app.route('/stats')
@app.route('/stats/<category>')
@app.route('/stats/<category>/<stat>')
def stats_page(category='custom', stat=None):
    """Ranks every player on one stat, next to a searchable list of all stats."""
    players = list(PLAYER_FILES_DATA.values())
    index = display.stat_index(players)
    category = display.full_key(category)
    if index and category not in index:
        abort(404)
    stats = index.get(category, {})
    if stat:
        stat = display.full_key(stat)
        if stat not in stats:
            abort(404)
    elif category == 'minecraft:custom':
        stat = 'minecraft:play_time'
    else:
        stat = max(stats, key=stats.get)
    query = request.args.get('q', '').strip()
    return render_template(
        'stats.html', index=index, query=query,
        entries=display.stat_list(index, category, query),
        ranking=display.ranking(players, category, stat),
        chart=progress.stat_chart(HISTORY, players, category, stat) if stat else None,
    )

@app.route('/advancements')
def advancements_page():
    players = list(PLAYER_FILES_DATA.values())
    return render_template(
        'advancements.html', player_count=len(players),
        groups=display.advancement_groups(players, ALL_ADVANCEMENTS_DATA),
    )

@app.route('/map')
def map_page():
    return render_template('map.html')

@app.route('/sitemap.xml')
def sitemap():
    """The pages worth finding in a search. Single-stat pages are left out: there are thousands."""
    paths = [url_for(page) for page in ('index', 'stats_page', 'advancements_page', 'map_page')]
    paths += [url_for('player_page', player_id=player_id) for player_id in PLAYER_FILES_DATA]
    return Response(render_template('sitemap.xml', paths=paths), mimetype='application/xml')

@app.route('/robots.txt')
def robots():
    return Response(f'User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n', mimetype='text/plain')

@app.route('/google40cbaead9832d826.html')
def google_verification():
    """Proves to Google Search Console who owns the site. It checks again now and then, so keep it."""
    return 'google-site-verification: google40cbaead9832d826.html'

@app.errorhandler(404)
def not_found(error):
    if request.path.startswith('/api/'):
        return error
    return render_template('404.html'), 404


# --- JSON API ---

@app.route('/api/players')
def get_players():
    """Returns the list of players found on the server."""
    return jsonify(list(PLAYER_FILES_DATA.values()))

@app.route('/api/player_data/<player_id>')
def get_player_data(player_id):
    """Returns the full data for a single player by their ID."""
    if player_id in PLAYER_FILES_DATA:
        return jsonify(PLAYER_FILES_DATA[player_id])
    return jsonify({"error": "Player not found"}), 404

@app.route('/api/stats_categories')
def get_stats_categories():
    """Aggregates all unique statistic types from all server players."""
    categories = {}
    for player_data in PLAYER_FILES_DATA.values():
        player_stats = display.player_stats(player_data)
        if player_stats:
            for category_key, stats_dict in player_stats.items():
                if category_key not in categories:
                    categories[category_key] = set()
                if isinstance(stats_dict, dict):
                    categories[category_key].update(stats_dict.keys())
    
    for cat in categories: 
        categories[cat] = sorted(list(categories[cat]))
        
    return jsonify(categories)

@app.route('/api/advancements_list')
def get_advancements_list():
    """Returns the master list of all possible advancements."""
    return jsonify(ALL_ADVANCEMENTS_DATA)


# --- Application Startup ---
load_all_data()

@app.route('/api/stats/selected', methods=['POST'])
def get_selected_player_stats():
    data = request.get_json()
    player_ids = data.get('player_ids', [])

    if not player_ids:
        return jsonify({"error": "No player IDs provided"}), 400

    selected = [PLAYER_FILES_DATA[p] for p in player_ids if p in PLAYER_FILES_DATA]
    per_player = [display.player_totals(p) for p in selected]

    def total(key):
        return sum(t[key] for t in per_player)

    return jsonify({
        'total_days_played': total('play_time') / 1728000,
        'total_crafted': total('crafted'),
        'total_dropped': total('dropped'),
        'total_picked_up': total('picked_up'),
        'total_used': total('used'),
        'total_broken': total('broken'),
        'total_mined': total('mined'),
        'total_mob_kills': total('mob_kills'),
        'total_deaths': total('deaths'),
        'total_distance_blocks': total('distance') / 100
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')