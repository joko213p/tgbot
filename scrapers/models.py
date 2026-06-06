"""
Modèle de données partagé entre les scrapers et l'expéditeur.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MediaItem:
    """Représente un média téléchargeable."""
    url: str                           # URL directe du fichier
    media_type: str                    # "photo" | "video"
    caption: Optional[str] = None     # Légende optionnelle
    filename: Optional[str] = None    # Nom de fichier suggéré
    # Métadonnées optionnelles
    source: str = ""                  # "instagram" | "tiktok"
    category: str = ""                # "post" | "story" | "highlight" | "video" | "slideshow"
