"""
Définition des menus inline (boutons Telegram).
Convention des callback_data : <plateforme>:<action>:<username>
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


# ── Instagram ──────────────────────────────────────────────────────────────────

def instagram_menu(username: str) -> InlineKeyboardMarkup:
    """Menu de téléchargement Instagram."""
    u = username
    keyboard = [
        [InlineKeyboardButton("📸  Photos (posts)", callback_data=f"ig:photos:{u}")],
        [InlineKeyboardButton("📖  Stories actives",  callback_data=f"ig:stories:{u}")],
        [InlineKeyboardButton("⭐  Highlights",        callback_data=f"ig:highlights:{u}")],
        [InlineKeyboardButton("📦  Tout télécharger (sans Reels)", callback_data=f"ig:all:{u}")],
        [InlineKeyboardButton("❌  Annuler",           callback_data="cancel")],
    ]
    return InlineKeyboardMarkup(keyboard)


# ── TikTok ─────────────────────────────────────────────────────────────────────

def tiktok_menu(username: str) -> InlineKeyboardMarkup:
    """Menu de téléchargement TikTok."""
    u = username
    keyboard = [
        [InlineKeyboardButton("🎬  Vidéos",           callback_data=f"tt:videos:{u}")],
        [InlineKeyboardButton("🖼️  Photos (slideshow)", callback_data=f"tt:photos:{u}")],
        [InlineKeyboardButton("📦  Tout télécharger", callback_data=f"tt:all:{u}")],
        [InlineKeyboardButton("❌  Annuler",          callback_data="cancel")],
    ]
    return InlineKeyboardMarkup(keyboard)
