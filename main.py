import asyncio
import logging
# Importamos la configuración y el monitor desde nuestro paquete src
from src.config import CHECK_INTERVAL, LOG_FILE
from src.forum import ForumMonitor

# Configuración Global de Logs (Para ver qué pasa en consola y archivo)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("Main")

async def main():
    logger.info("--- INICIANDO BOT v2.0 (MODULAR) ---")
    
    # Instanciamos el monitor
    monitor = ForumMonitor()

    while True:
        try:
            # Ejecutamos una revisión
            await monitor.check_updates()
        except Exception as e:
            logger.critical(f"Error en ciclo principal: {e}")
        
        # Esperamos antes de la próxima revisión
        logger.info(f"Esperando {CHECK_INTERVAL} segundos...")
        await asyncio.sleep(CHECK_INTERVAL)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot detenido por el usuario.")