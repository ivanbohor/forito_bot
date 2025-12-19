import requests
import telegram
import asyncio
from bs4 import BeautifulSoup
import os
from telegram.constants import ParseMode
from urllib.parse import urljoin, urlparse, parse_qs, unquote
import datetime
from dotenv import load_dotenv

load_dotenv()

# --- CONFIGURACIÓN ---
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

BASE_URL = 'https://foros.3dgames.com.ar/'
THREAD_PATH = 'threads/942062-ofertas-online-argentina/' 
TIEMPO_DE_ESPERA = 200
MAX_PAGES_TO_CHECK = 10

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36'
}

LAST_POST_ID_FILE = 'ultimo_post_id.txt'
TELEGRAM_MAX_LEN = 4096

# --- Funciones de Guardado y Lectura (sin cambios) ---
def guardar_ultimo_id(post_id):
    if not str(post_id).isdigit(): return
    try:
        with open(LAST_POST_ID_FILE, 'w') as f: f.write(str(post_id))
        print(f"Estado guardado. Referencia actual: {post_id}")
    except Exception as e: print(f"Error al guardar ID: {e}")

def leer_ultimo_id():
    try:
        if os.path.exists(LAST_POST_ID_FILE):
            with open(LAST_POST_ID_FILE, 'r') as f:
                content = f.read().strip()
                return content if content.isdigit() else None
    except Exception as e: print(f"Error al leer ID: {e}")
    return None

# --- FUNCIÓN DE ENVÍO (SIN BOTONES) ---
async def enviar_notificacion(mensaje, post_id, image_url=None):
    try:
        bot = telegram.Bot(token=TELEGRAM_TOKEN)
        
        if image_url:
            print(f"DEBUG: Enviando Post {post_id} CON IMAGEN: {image_url}")
            if len(mensaje) > 1024: mensaje = mensaje[:1021] + "..."
            await bot.send_photo(
                chat_id=TELEGRAM_CHAT_ID, 
                photo=image_url, 
                caption=mensaje,
                parse_mode=ParseMode.HTML
            )
            print(f"Notificación con imagen enviada (Post {post_id}).")
        else:
            print(f"DEBUG: Enviando Post {post_id} SIN IMAGEN.")
            if len(mensaje) > TELEGRAM_MAX_LEN: mensaje = mensaje[:TELEGRAM_MAX_LEN - 3] + "..."
            await bot.send_message(
                chat_id=TELEGRAM_CHAT_ID, 
                text=mensaje, 
                parse_mode=ParseMode.HTML, 
                disable_web_page_preview=True
            )
            print(f"Notificación de texto enviada (Post {post_id}).")
            
    except Exception as e: 
        print(f"Error al enviar notificación (Post {post_id}): {e}")
        if image_url:
            print("DEBUG: Envío de foto falló. Enviando como texto con link a la imagen...")
            mensaje_con_fallback = f"{mensaje}\n\n<b>Imagen (falló la carga):</b> {image_url}"
            await enviar_notificacion(mensaje_con_fallback, post_id, image_url=None)

# --- Funciones de Navegación y Extracción (sin cambios) ---
def get_page_soup(url):
    try:
        response = requests.get(url, headers=HEADERS)
        response.raise_for_status()
        return BeautifulSoup(response.content, 'html.parser')
    except requests.RequestException as e:
        print(f"Error al obtener la página {url}: {e}")
        return None

def get_post_id(post_element):
    link_tag = post_element.find('a', class_='postcounter')
    if link_tag and link_tag.has_attr('href'):
        href = link_tag['href']
        if '#post' in href:
            post_id = href.split('#post')[-1]
            if post_id.isdigit(): return post_id
    return None

# --- LÓGICA PRINCIPAL (v3.0 - sin cambios) ---
async def revisar_foro_con_catchup():
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("ERROR: Faltan secretos en el archivo .env")
        return

    ultimo_mensaje_id_enviado = leer_ultimo_id()
    
    print("Accediendo al hilo para encontrar la última página...")
    initial_soup = get_page_soup(urljoin(BASE_URL, THREAD_PATH))
    if not initial_soup: return

    last_page_span = initial_soup.find('span', class_='first_last')
    current_page_url = urljoin(BASE_URL, last_page_span.find('a')['href']) if last_page_span else urljoin(BASE_URL, THREAD_PATH)

    if ultimo_mensaje_id_enviado is None:
        print("Primera ejecución: Estableciendo punto de partida...")
        soup = get_page_soup(current_page_url)
        if soup and (posts := soup.find_all('li', class_='postbitlegacy')):
            primer_post_id = get_post_id(posts[0])
            if primer_post_id:
                guardar_ultimo_id(primer_post_id)
                print(f"Punto de partida establecido en el post #{primer_post_id}.")
        return

    all_new_posts = []
    found_last_read_post = False
    pages_checked = 0

    while not found_last_read_post and pages_checked < MAX_PAGES_TO_CHECK:
        print(f"Revisando página: {current_page_url}")
        soup = get_page_soup(current_page_url)
        if not soup: break
        
        pages_checked += 1
        posts = soup.find_all('li', class_='postbitlegacy')
        if not posts: break

        post_ids_in_page = {get_post_id(p) for p in posts if get_post_id(p)}
        if ultimo_mensaje_id_enviado in post_ids_in_page:
            found_last_read_post = True
            print(f"Encontrado el último post leído (#{ultimo_mensaje_id_enviado}).")
            for post in reversed(posts):
                post_id = get_post_id(post)
                if post_id and int(post_id) > int(ultimo_mensaje_id_enviado):
                    all_new_posts.append(post)
        else:
            print("El último post leído no está en esta página. Retrocediendo...")
            all_new_posts.extend(posts)
            prev_link = soup.find('a', rel='prev')
            if prev_link:
                current_page_url = urljoin(BASE_URL, prev_link['href'])
            else:
                print("No hay más páginas anteriores.")
                break
    
    if all_new_posts:
        print(f"Se encontraron {len(all_new_posts)} mensajes nuevos en total.")
        all_new_posts.sort(key=lambda p: int(get_post_id(p) or 0))

        for post in all_new_posts:
            post_id = get_post_id(post)
            if not post_id: continue
            
            message_content = post.find('div', id=f'post_message_{post_id}')
            if message_content:
                
                print(f"\n--- Procesando Post #{post_id} ---")
                
                texto_cita = ""
                texto_respuesta = ""
                texto_enlaces = "\n\n<b>Enlaces:</b>\n"
                url_imagen = None
                links_agregados = False

                username = "N/A"
                if (username_tag := post.find('a', class_='bigusername')) or \
                   (username_tag := post.find('span', class_='bigusername')):
                    username = username_tag.get_text(strip=True)

                # 1. PROCESAR CITA
                quote_container = message_content.find('div', class_='quote_container')
                if quote_container:
                    texto_cita = quote_container.get_text("\n", strip=True)
                    # PROTECCIÓN ANTI-CRASH: Usamos repr() para imprimir caracteres raros de forma segura
                    print(f"DEBUG: Cita encontrada: {repr(texto_cita[:30])}...")
                    quote_container.decompose()
                
                # 2. ENCONTRAR Y GUARDAR TODO EL CONTENIDO MULTIMEDIA
                links_de_texto = []
                for link in message_content.find_all('a'):
                    link_url = link.get('href')
                    link_texto_interno = link.get_text(strip=True)
                    if link_url and link_texto_interno and not link_url.startswith(('mailto:', 'javascript:')):
                        links_de_texto.append(f'• <a href="{urljoin(BASE_URL, link_url)}">{link_texto_interno}</a>\n')
                        links_agregados = True
                        # PROTECCIÓN ANTI-CRASH
                        print(f"DEBUG: Link de texto encontrado: {repr(link_texto_interno)}")
                        
                if not url_imagen:
                    iframe_tag = message_content.find('iframe')
                    if iframe_tag and 'external-image.php' in iframe_tag.get('src', ''):
                        try:
                            parsed_url = urlparse(iframe_tag['src'])
                            query_params = parse_qs(parsed_url.query)
                            if 'url' in query_params:
                                url_imagen = unquote(query_params['url'][0])
                                print(f"DEBUG: Imagen de iframe encontrada: {url_imagen}")
                        except Exception as e:
                            print(f"DEBUG: Error al parsear iframe: {e}")
                
                if not url_imagen:
                    img_tag = message_content.find('img')
                    if img_tag and img_tag.get('src') and not img_tag['src'].startswith(('images/smilies', 'data:', 'images/misc')):
                        url_imagen = urljoin(BASE_URL, img_tag['src'])
                        print(f"DEBUG: Imagen suelta encontrada: {url_imagen}")

                # 3. LIMPIAR EL POST
                for tag in message_content.find_all(['a', 'img', 'iframe']):
                    tag.decompose()

                # 4. OBTENER TEXTO RESTANTE
                texto_respuesta = message_content.get_text("\n", strip=True)
                # PROTECCIÓN ANTI-CRASH: Esta era la línea que fallaba
                print(f"DEBUG: Texto restante: {repr(texto_respuesta[:50])}...")

                # 5. CONSTRUIR EL MENSAJE
                mensaje_final = ""
                if texto_cita:
                    mensaje_final = f"<i>{texto_cita}</i>"
                    if texto_respuesta.strip() or url_imagen or links_agregados:
                        print("DEBUG: Es respuesta con contenido, agregando 'Respuesta de...'")
                        mensaje_final += f"\n\n<b>Respuesta de {username}:</b>\n{texto_respuesta}"
                    else:
                        print("DEBUG: Es respuesta sin contenido, NO se agrega 'Respuesta de...'")
                else:
                    print("DEBUG: Es un post nuevo.")
                    mensaje_final = texto_respuesta
                
                if not links_agregados:
                    texto_enlaces = ""
                else:
                    print("DEBUG: Mensaje final incluirá sección de Enlaces.")
                    for link_str in links_de_texto:
                        texto_enlaces += link_str

                mensaje_formateado = (
                    f"{mensaje_final}"
                    f"{texto_enlaces}\n"
                    f"<a href='{urljoin(BASE_URL, f'showthread.php?p={post_id}#post{post_id}')}'>Ir al post original</a>"
                )
                
                await enviar_notificacion(mensaje_formateado, post_id, url_imagen)
                guardar_ultimo_id(post_id)
                await asyncio.sleep(1)
    else:
        print("No hay mensajes nuevos posteriores al último registrado.")

async def main():
    print(f"Iniciando bot notificador (Versión 3.6 'Anti-Crash')... {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    while True:
        await revisar_foro_con_catchup()
        
        now = datetime.datetime.now()
        current_time_str = now.strftime("%H:%M:%S")
        
        print(f"Última revisión completada a las {current_time_str}.")
        print(f"Próxima revisión en {TIEMPO_DE_ESPERA} segundos...")
        await asyncio.sleep(TIEMPO_DE_ESPERA)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBot detenido.")