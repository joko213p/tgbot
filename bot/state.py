"""
Stockage d'état partagé entre les handlers.
Chaque utilisateur Telegram a son propre état (plateforme détectée, username cible, etc.).
"""

from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class UserSession:
    """Données de session pour un utilisateur Telegram."""
    platform: Optional[str] = None          # "instagram" | "tiktok"
    target_username: Optional[str] = None   # username cible sans @
    target_url: Optional[str] = None        # URL originale
    downloading: bool = False               # verrou anti-double-clic


# Dictionnaire global : chat_id → UserSession
_sessions: Dict[int, UserSession] = {}


def get_session(chat_id: int) -> UserSession:
    """Retourne (ou crée) la session d'un utilisateur."""
    if chat_id not in _sessions:
        _sessions[chat_id] = UserSession()
    return _sessions[chat_id]


def reset_session(chat_id: int) -> None:
    """Réinitialise la session d'un utilisateur."""
    _sessions[chat_id] = UserSession()
