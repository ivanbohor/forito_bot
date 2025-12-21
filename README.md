# Monitor de Ofertas Asíncrono (3DGames Forum)

> **Bot de monitoreo en tiempo real desarrollado con Python, diseñado para alta concurrencia y escalabilidad.**

![Python Version](https://img.shields.io/badge/python-3.10%2B-blue?logo=python)
![Architecture](https://img.shields.io/badge/architecture-modular-green)
![Status](https://img.shields.io/badge/status-active-success)

Este proyecto automatiza la búsqueda de ofertas en foros de alta actividad. Originalmente un script secuencial, fue **refactorizado completamente** hacia una arquitectura **Modular y Orientada a Objetos (OOP)**, implementando **I/O Asíncrono** para maximizar el rendimiento.

##  Características Clave

* **Arquitectura No Bloqueante:** Utiliza `asyncio` y `aiohttp` para realizar peticiones HTTP y envíos a Telegram sin detener el ciclo de ejecución principal.
* **Diseño Modular (SoC):** Separación estricta de responsabilidades:
    * `src/forum.py`: Lógica de scraping y parsing (BeautifulSoup).
    * `src/notifications.py`: Gestión de mensajería (Telegram API).
    * `src/storage.py`: Persistencia de estado local.
    * `src/models.py`: Definición de contratos de datos (Data Classes).
* **Sistema "Catch-up":** Algoritmo inteligente que recupera ofertas perdidas si el bot estuvo desconectado, revisando páginas hacia atrás hasta encontrar el último punto de control.

## 🛠️ Tecnologías

* **Lenguaje:** Python 3.10+
* **Core:** `asyncio`
* **Web Scraping:** `aiohttp` (Cliente Async), `BeautifulSoup4` (Parsing)
* **Notificaciones:** `python-telegram-bot`
* **Gestión de Configuración:** `python-dotenv`

## 📂 Estructura del Proyecto

```text
/
├── main.py               # Punto de entrada (Entry Point)
├── requirements.txt      # Dependencias
├── .env                  # Variables de entorno (Token, IDs)
├── ultimo_post_id.txt    # Persistencia simple de estado
└── src/                  # Código Fuente Modular
    ├── config.py         # Configuración centralizada
    ├── models.py         # Data Classes (ForumPost)
    ├── forum.py          # Lógica de Scraping (AsyncFetcher, ForumMonitor)
    ├── notifications.py  # Servicio de Notificaciones
    └── storage.py        # Gestor de Estado

Instalación y Uso

1. Clonar el repositorio

git clone [https://github.com/TU_USUARIO/bot-ofertas-telegram.git](https://github.com/TU_USUARIO/bot-ofertas-telegram.git)
cd bot-ofertas-telegram

2. Configurar entorno virtual

python -m venv .venv
# En Windows:
.venv\Scripts\activate
# En Linux/Mac:
source .venv/bin/activate

3. Instalar dependencias

pip install -r requirements.txt

4. Configurar Variables de Entorno
Crear un archivo .env en la raíz con el siguiente contenido:

TELEGRAM_TOKEN=tu_token_aqui
TELEGRAM_CHAT_ID=tu_chat_id_aqui

5. Ejecutar

python main.py

