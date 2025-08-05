import requests
import telegram
import asyncio
from bs4 import BeautifulSoup
import os
from telegram.constants import ParseMode
from urllib.parse import urljoin

# --- CONFIGURACIÓN ---
TELEGRAM_TOKEN = '7646555217:AAFskw57OZR_VfPD8vM36AT-886SqMZ-eU8' # No olvides poner tu token
TELEGRAM_CHAT_ID = '1530733249'  # Y tu chat ID

BASE_THREAD_URL = 'https://foros.3dgames.com.ar/threads/942062-ofertas-online-argentina/'
TIEMPO_DE_ESPERA = 200

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36'
}

LAST_POST_ID_FILE = 'ultimo_post_id.txt'
TELEGRAM_MAX_LEN = 4096

def guardar_ultimo_id(post_id):
    if not str(post_id).isdigit():
        print(f"ERROR CRÍTICO: Se intentó guardar un ID no numérico: '{post_id}'. No se guardará.")
        return
    try:
        with open(LAST_POST_ID_FILE, 'w') as f:
            f.write(str(post_id))
        print(f"Estado guardado. El último post de referencia es ahora: {post_id}")
    except Exception as e:
        print(f"Error al guardar el último ID: {e}")

def leer_ultimo_id():
    try:
        if os.path.exists(LAST_POST_ID_FILE):
            with open(LAST_POST_ID_FILE, 'r') as f:
                content = f.read().strip()
                return content if content.isdigit() else None
    except Exception as e:
        print(f"Error al leer el último ID: {e}")
    return None

async def enviar_notificacion(mensaje):
    try:
        bot = telegram.Bot(token=TELEGRAM_TOKEN)
        if len(mensaje) <= TELEGRAM_MAX_LEN:
            await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=mensaje, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
            print("Notificación enviada con éxito.")
        else:
            # Lógica para dividir mensajes (opcional, pero recomendada)
            print(f"Mensaje demasiado largo ({len(mensaje)} caracteres). Dividiendo...")
            partes = []
            while len(mensaje) > 0:
                corte = min(len(mensaje), 4000)
                partes.append(mensaje[:corte])
                mensaje = mensaje[corte:]
            for i, parte in enumerate(partes):
                texto_parte = f"{parte}\n\n<i>(Parte {i+1}/{len(partes)})</i>"
                await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=texto_parte, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
                print(f"Enviada parte {i+1}/{len(partes)}.")
                await asyncio.sleep(1)
    except Exception as e:
        print(f"Error al enviar notificación: {e}")

# MODIFICADO SEGÚN TU PROPUESTA: Selector más preciso
def get_last_page_url():
    try:
        print("Buscando el enlace a la última página...")
        response = requests.get(BASE_THREAD_URL, headers=HEADERS)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        last_span = soup.find('span', class_='first_last')
        if last_span:
            last_link = last_span.find('a')
            if last_link and last_link.has_attr('href'):
                full_url = urljoin(BASE_THREAD_URL, last_link['href'])
                print(f"Última página encontrada: {full_url}")
                return full_url
        print("No se encontró el botón 'Última'. Se usará la URL base (probablemente hilo de una sola página).")
        return BASE_THREAD_URL
    except requests.RequestException as e:
        print(f"Error al buscar la última página: {e}")
        return None

# MODIFICADO SEGÚN TU PROPUESTA: Extrae el ID real del link
def get_post_id(post_element):
    """Extrae el ID real del post desde el link del contador."""
    link_tag = post_element.find('a', class_='postcounter')
    if link_tag and link_tag.has_attr('href'):
        href = link_tag['href']
        if '#post' in href:
            post_id = href.split('#post')[-1]
            if post_id.isdigit():
                return post_id
    return None

async def revisar_foro():
    ultimo_mensaje_id_enviado = leer_ultimo_id()
    
    forum_url = get_last_page_url()
    if not forum_url:
        print("No se pudo obtener la URL del foro.")
        return

    print(f"Revisando {forum_url}...")
    
    try:
        pagina = requests.get(forum_url, headers=HEADERS)
        pagina.raise_for_status()
        soup = BeautifulSoup(pagina.content, 'html.parser')
        posts = soup.find_all('li', class_='postbitlegacy')
        
        if not posts:
            print("No se encontraron posts en la página.")
            return

        # NUEVA LÓGICA DE INICIO (SEGÚN TU PROPUESTA)
        if ultimo_mensaje_id_enviado is None:
            print("Primera ejecución: Estableciendo punto de partida...")
            primer_post_id = get_post_id(posts[0]) # Toma el primer post de la página
            if primer_post_id:
                guardar_ultimo_id(primer_post_id)
                print(f"Punto de partida establecido en el post #{primer_post_id}. Las notificaciones comenzarán en la próxima revisión.")
            else:
                print("No se pudo establecer un punto de partida. Reintentando...")
            return # Termina la función aquí en la primera ejecución

        # Lógica de notificación para ejecuciones normales
        nuevos_mensajes = []
        print(f"Buscando posts posteriores a: {ultimo_mensaje_id_enviado}")
        for post in reversed(posts):
            post_id = get_post_id(post)
            if not post_id: continue
            
            if int(post_id) <= int(ultimo_mensaje_id_enviado): continue

            username_tag = post.find('a', class_='bigusername')
            username = username_tag.get_text(strip=True) if username_tag else "Usuario Desconocido"
            
            message_content_tag = post.find('div', id=f'post_message_{post_id}')
            if message_content_tag:
                texto_mensaje = message_content_tag.get_text("\n", strip=True)
                mensaje_formateado = (
                    f"<b>Nuevo Mensaje de:</b> {username}\n\n"
                    f"{texto_mensaje}\n\n"
                    f"<a href='{forum_url}#{post_id}'>Ir al mensaje</a>"
                )
                nuevos_mensajes.append((post_id, mensaje_formateado))

        if nuevos_mensajes:
            print(f"Se encontraron {len(nuevos_mensajes)} mensajes nuevos.")
            # Ordenamos por ID para enviar en orden cronológico
            nuevos_mensajes.sort(key=lambda x: int(x[0]))
            for post_id, mensaje in nuevos_mensajes:
                await enviar_notificacion(mensaje)
                guardar_ultimo_id(post_id) # Actualiza el ID con cada mensaje enviado
                await asyncio.sleep(1)
        else:
            print("No hay mensajes nuevos posteriores al último registrado.")

    except requests.RequestException as e:
        print(f"Error al conectar con el foro: {e}")
    except Exception as e:
        print(f"Ocurrió un error inesperado: {e}")

async def main():
    print("Iniciando bot notificador de ofertas (Versión por Ivano)")
    while True:
        await revisar_foro()
        print(f"Próxima revisión en {TIEMPO_DE_ESPERA} segundos...")
        await asyncio.sleep(TIEMPO_DE_ESPERA)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBot detenido por el usuario.")