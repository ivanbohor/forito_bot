from dataclasses import dataclass, field
from typing import Optional, List

@dataclass
class ForumPost:
    """Modelo de datos que representa un post procesado."""
    id: str
    author: str
    content_text: str
    original_url: str
    quote_text: Optional[str] = None
    image_url: Optional[str] = None
    # Usamos field(default_factory=list) para evitar errores comunes en listas mutables
    links: List[str] = field(default_factory=list)