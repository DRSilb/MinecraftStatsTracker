import json
import os
import re
import requests
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
import logging
import tempfile
import shutil
import time # Import the time module for adding delays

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

def fetch_bedrock_gamertag(xuid):
    """Fetches a Bedrock player's gamertag from the OpenXBL API."""
    if not xuid:
        return None
    
    # IMPORTANT: Keep your API keys secure and do not hardcode them in production apps.
    # Consider using environment variables instead. (this is not used anymore)
    api_key = "3996e1ca-e904-460e-9224-66669daba74f"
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

def fetch_java_username(uuid):
    """Fetches a Java player's username from the Mojang API with proper headers."""
    clean_uuid = uuid.strip().rstrip('_')
    if not is_uuid(clean_uuid):
        return uuid
    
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
            return response.json().get('name', clean_uuid)
        
        # If we get a 429 (Rate Limit), log it so you know why names are missing
        if response.status_code == 429:
            logging.warning(f"Mojang Rate Limit hit for {formatted_uuid}. Using UUID instead.")
            
        return clean_uuid
    except Exception as e:
        logging.error(f"Error fetching username for {formatted_uuid}: {e}")
        return clean_uuid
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

            if player_type == 'java':
                username = fetch_java_username(p_id)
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

def load_all_data():
    """Loads all data from the server's predefined directories on startup."""
    global PLAYER_FILES_DATA, ALL_ADVANCEMENTS_DATA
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
    logging.info(f"--- Server Data Loading Complete. {len(PLAYER_FILES_DATA)} unique players processed. ---")


# --- Flask Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/upload_and_process_user_files', methods=['POST'])
def upload_and_process_user_files():
    """
    Handles user-uploaded stats and advancements files, processes them, and returns merged data and any errors.
    """
    stats_files = request.files.getlist('stats_files')
    advancements_files = request.files.getlist('advancements_files')

    if not stats_files and not advancements_files:
        return jsonify({"error": "No files were uploaded."}), 400
    
    # The check now only needs to validate the UUID format, not the player type.
    stats_map = {f.filename[:-5]: f for f in stats_files if f.filename.endswith('.json') and is_uuid(f.filename[:-5])}
    advancements_map = {f.filename[:-5]: f for f in advancements_files if f.filename.endswith('.json') and is_uuid(f.filename[:-5])}
    
    errors = []
    all_uuids = set(stats_map.keys()) | set(advancements_map.keys())

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_stats_dir = os.path.join(temp_dir, 'stats')
            temp_advancements_dir = os.path.join(temp_dir, 'advancements')
            os.makedirs(temp_stats_dir)
            os.makedirs(temp_advancements_dir)

            for uuid in all_uuids:
                if uuid in stats_map and uuid in advancements_map:
                    stats_map[uuid].save(os.path.join(temp_stats_dir, f"{uuid}.json"))
                    advancements_map[uuid].save(os.path.join(temp_advancements_dir, f"{uuid}.json"))
                elif uuid in stats_map:
                    errors.append(f"Mismatch: Stats file for {stats_map[uuid].filename} provided, but no matching advancements file.")
                elif uuid in advancements_map:
                    errors.append(f"Mismatch: Advancements file for {advancements_map[uuid].filename} provided, but no matching stats file.")

            processed_data = process_player_files_from_dirs(temp_stats_dir, temp_advancements_dir)
            player_list = list(processed_data.values())
            
            return jsonify({"processed_players": player_list, "errors": errors, "player_count": len(player_list)})

    except Exception as e:
        logging.error(f"An unexpected error occurred during file upload: {e}", exc_info=True)
        return jsonify({"error": "An internal server error occurred."}), 500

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
        player_stats = player_data.get("stats_data", {}).get("stats")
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
    uploaded_players = data.get('uploaded_players', {})

    if not player_ids:
        return jsonify({"error": "No player IDs provided"}), 400

    total_play_time = 0
    total_crafted = 0
    total_dropped = 0
    total_picked_up = 0
    total_used = 0
    total_broken = 0
    total_mined = 0
    total_mob_kills = 0
    total_deaths = 0
    total_distance = 0

    for player_id in player_ids:
        player_data = uploaded_players.get(player_id) or PLAYER_FILES_DATA.get(player_id)
        if not player_data or not player_data.get('has_stats'):
            continue

        stats_data = player_data.get('stats_data', {}).get('stats', {})
        total_play_time += stats_data.get('minecraft:custom', {}).get('minecraft:play_time', 0)
        total_crafted += sum(stats_data.get('minecraft:crafted', {}).values())
        total_dropped += sum(stats_data.get('minecraft:dropped', {}).values())
        total_picked_up += sum(stats_data.get('minecraft:picked_up', {}).values())
        total_used += sum(stats_data.get('minecraft:used', {}).values())
        total_broken += sum(stats_data.get('minecraft:broken', {}).values())
        total_mined += sum(stats_data.get('minecraft:mined', {}).values())
        total_mob_kills += stats_data.get('minecraft:custom', {}).get('minecraft:mob_kills', 0)
        total_deaths += stats_data.get('minecraft:custom', {}).get('minecraft:deaths', 0)
        for key, value in stats_data.get('minecraft:custom', {}).items():
            if 'one_cm' in key:
                total_distance += value

    total_days_played = total_play_time / 1728000
    total_distance_blocks = total_distance / 100

    return jsonify({
        'total_days_played': total_days_played,
        'total_crafted': total_crafted,
        'total_dropped': total_dropped,
        'total_picked_up': total_picked_up,
        'total_used': total_used,
        'total_broken': total_broken,
        'total_mined': total_mined,
        'total_mob_kills': total_mob_kills,
        'total_deaths': total_deaths,
        'total_distance_blocks': total_distance_blocks
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')