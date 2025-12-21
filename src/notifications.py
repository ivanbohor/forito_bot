import logging
from telegram import Bot
from telegram.constants import ParseMode
from src.models import ForumPost
from src.config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID

logger = logging.getLogger(__name__)

class TelegramNotifier:
    def __init__(self):
        # Verificamos credenciales al iniciar
        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            raise ValueError("Faltan credenciales de Telegram en .env")
        
        self.bot = Bot(token=TELEGRAM_TOKEN)
        self.chat_id = TELEGRAM_CHAT_ID

    async def send_post(self, post: ForumPost):
        """Recibe un objeto ForumPost y lo envía formateado a Telegram."""
        try:
            # --- 1. Construcción del mensaje de texto ---
            message = ""
            if post.quote_text:
                message += f"<i>{post.quote_text}</i>\n\n"
            
            # Si es respuesta, agregamos cabecera
            has_content = bool(post.content_text.strip() or post.image_url or post.links)
            if post.quote_text and has_content:
                 message += f"<b>Respuesta de {post.author}:</b>\n"
            
            message += post.content_text

            if post.links:
                message += "\n\n<b>Enlaces:</b>\n" + "".join(post.links)

            message += f"\n<a href='{post.original_url}'>Ir al post original</a>"

            # --- 2. Lógica de Envío (Imagen vs Texto) ---
            if post.image_url:
                try:
                    # Telegram tiene límite de 1024 caracteres para el texto de fotos (caption)
                    caption = message[:1000] + "..." if len(message) > 1024 else message
                    
                    await self.bot.send_photo(
                        chat_id=self.chat_id,
                        photo=post.image_url,
                        caption=caption,
                        parse_mode=ParseMode.HTML
                    )
                    logger.info(f"Post {post.id} enviado con imagen.")
                    return # Éxito, salimos
                except Exception as img_err:
                    logger.warning(f"Error enviando imagen: {img_err}. Reintentando solo texto.")
                    # Si falla la imagen, agregamos el link al texto y seguimos abajo
                    message += f"\n\n(Img fallida: {post.image_url})"
            
            # Envío de texto plano (Límite 4096 caracteres)
            clean_text = message[:4090] + "..." if len(message) > 4096 else message
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=clean_text,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True
            )
            logger.info(f"Post {post.id} enviado solo texto.")

        except Exception as e:
            logger.error(f"Error crítico enviando notificación: {e}")