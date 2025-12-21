import asyncio
import logging
import aiohttp
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, parse_qs, unquote

# Importamos nuestros propios módulos
from src.config import BASE_URL, THREAD_PATH, MAX_PAGES_TO_CHECK
from src.models import ForumPost
from src.storage import StateManager
from src.notifications import TelegramNotifier

logger = logging.getLogger(__name__)

class AsyncFetcher:
    """Cliente HTTP asíncrono para descargar páginas sin bloquear."""
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36'
        }

    async def get_soup(self, url):
        async with aiohttp.ClientSession() as session:
            try:
                # timeout=20 evita que se quede colgado si el foro no responde
                async with session.get(url, headers=self.headers, timeout=20) as response:
                    if response.status == 200:
                        html = await response.text()
                        return BeautifulSoup(html, 'html.parser')
                    else:
                        logger.warning(f"Status {response.status} en {url}")
            except Exception as e:
                logger.error(f"Error conexión {url}: {e}")
        return None

class ForumMonitor:
    def __init__(self):
        self.state_manager = StateManager()
        self.fetcher = AsyncFetcher()
        self.notifier = TelegramNotifier() # Aquí conectamos el notificador
        self.base_url = BASE_URL

    def _extract_pid(self, element):
        """Busca el ID único del post en el HTML."""
        link = element.find('a', class_='postcounter')
        if link and '#post' in link.get('href', ''):
            pid = link['href'].split('#post')[-1]
            return pid if pid.isdigit() else None
        return None

    def _parse_post(self, html, pid) -> ForumPost:
        """Convierte HTML sucio en un objeto ForumPost limpio."""
        msg = html.find('div', id=f'post_message_{pid}')
        if not msg: return None

        # 1. Autor
        author = "N/A"
        if user_tag := (html.find('a', class_='bigusername') or html.find('span', class_='bigusername')):
            author = user_tag.get_text(strip=True)

        # 2. Cita
        quote = None
        if q_div := msg.find('div', class_='quote_container'):
            quote = q_div.get_text("\n", strip=True)[:300] + "..."
            q_div.decompose() # Borramos la cita para no duplicar texto

        # 3. Imagen
        img_url = None
        if iframe := msg.find('iframe'):
             if 'external-image' in iframe.get('src', ''):
                 try: img_url = unquote(parse_qs(urlparse(iframe['src']).query)['url'][0])
                 except: pass
        if not img_url:
            if img := msg.find('img'):
                if img.get('src') and not img['src'].startswith(('images/', 'data:')):
                    img_url = urljoin(self.base_url, img['src'])

        # 4. Links
        links = []
        for a in msg.find_all('a'):
            href = a.get('href')
            text = a.get_text(strip=True)
            if href and text and not href.startswith(('mailto:', 'javascript:')):
                links.append(f'• <a href="{urljoin(self.base_url, href)}">{text}</a>\n')

        # Limpieza final de etiquetas HTML sobrantes
        for tag in msg.find_all(['a', 'img', 'iframe', 'div']): 
            tag.decompose()
        
        content = msg.get_text("\n", strip=True)
        orig_url = urljoin(self.base_url, f'showthread.php?p={pid}#post{pid}')

        return ForumPost(pid, author, content, orig_url, quote, img_url, links)

    async def check_updates(self):
        """Ciclo principal: Navega, busca nuevos posts y notifica."""
        last_id = self.state_manager.get_last_id()
        start_url = urljoin(self.base_url, THREAD_PATH)
        
        # 1. Vamos a la última página del hilo
        soup = await self.fetcher.get_soup(start_url)
        if not soup: return

        current_url = start_url
        if last_page := soup.find('span', class_='first_last'):
             current_url = urljoin(self.base_url, last_page.find('a')['href'])

        # CASO 1: Primera ejecución (No tenemos ID guardado)
        if not last_id:
            logger.info("Primera ejecución detectada. Guardando último post visible como referencia.")
            soup = await self.fetcher.get_soup(current_url)
            if soup and (posts := soup.find_all('li', class_='postbitlegacy')):
                if pid := self._extract_pid(posts[-1]):
                    self.state_manager.save_last_id(pid)
            return

        # CASO 2: Catch-up (Buscar posts nuevos hacia atrás)
        new_posts_html = []
        found = False
        pages_checked = 0

        while not found and pages_checked < MAX_PAGES_TO_CHECK:
            logger.info(f"Revisando página: {current_url}")
            soup = await self.fetcher.get_soup(current_url)
            if not soup: break
            
            posts = soup.find_all('li', class_='postbitlegacy')
            if not posts: break
            
            page_new = []
            # Revisamos de abajo hacia arriba (del más nuevo al más viejo)
            for p in reversed(posts):
                pid = self._extract_pid(p)
                if not pid: continue
                
                if int(pid) <= int(last_id):
                    found = True # ¡Encontramos donde nos quedamos!
                    break
                
                page_new.append(p) # Es nuevo, lo guardamos
            
            new_posts_html.extend(page_new)
            
            # Si no encontramos el ID viejo, seguimos buscando en la página anterior
            if not found:
                if prev := soup.find('a', rel='prev'):
                    current_url = urljoin(self.base_url, prev['href'])
                    pages_checked += 1
                else: break
        
        # Procesar encontrados (Ordenamos antiguo -> nuevo para enviar en orden)
        if new_posts_html:
            new_posts_html.reverse()
            logger.info(f"¡Encontrados {len(new_posts_html)} posts nuevos!")
            
            for html in new_posts_html:
                pid = self._extract_pid(html)
                if post_obj := self._parse_post(html, pid):
                    await self.notifier.send_post(post_obj)
                    self.state_manager.save_last_id(pid)
                    # Pausa de 2s para no saturar Telegram
                    await asyncio.sleep(2)
        else:
            logger.info("No se encontraron mensajes nuevos en este ciclo.")