import os
from dotenv import load_dotenv

# Carga las variables del archivo .env al inicio
load_dotenv()

# --- CONSTANTES DE TELEGRAM ---
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

# --- CONSTANTES DEL FORO ---
BASE_URL = 'https://foros.3dgames.com.ar/'
THREAD_PATH = 'threads/942062-ofertas-online-argentina/'
CHECK_INTERVAL = 200     # Segundos a esperar entre ciclos
MAX_PAGES_TO_CHECK = 10  # Cuántas páginas atrás revisar

# --- CONSTANTES DE ARCHIVOS ---
LAST_ID_FILE = 'ultimo_post_id.txt'
LOG_FILE = 'bot_activity.log'