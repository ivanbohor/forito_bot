import os
import logging
from src.config import LAST_ID_FILE

# Configuramos un logger específico para este módulo
logger = logging.getLogger(__name__)

class StateManager:
    """Maneja la persistencia (memoria) del último post leído."""
    
    def __init__(self, filename=LAST_ID_FILE):
        self.filename = filename

    def get_last_id(self):
        """Lee el ID del archivo. Retorna None si falla o no existe."""
        try:
            if os.path.exists(self.filename):
                with open(self.filename, 'r') as f:
                    content = f.read().strip()
                    if content.isdigit():
                        return content
        except Exception as e:
            logger.error(f"Error leyendo archivo de estado: {e}")
        return None

    def save_last_id(self, post_id: str):
        """Guarda el nuevo ID en el archivo."""
        if not str(post_id).isdigit(): 
            return
        
        try:
            with open(self.filename, 'w') as f:
                f.write(str(post_id))
            # No logueamos éxito siempre para no llenar el log de ruido
        except Exception as e:
            logger.error(f"Error guardando estado: {e}")