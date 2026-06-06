"""
Handler pour les messages texte : détecte la plateforme à partir d'une URL
ou d'un username, puis affiche le menu correspondant.
"""

import re
from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards import instagram_menu, tiktok_menu
from bot.state import get_session
from utils.logger import setup_logger

logger = setup_logger(__name__)

# ── Regex ──────────────────────────────────────────────────────────────────────
_IG_URL  = re.compile(r"instagram\.com/([A-Za-z0-9_.]+)/?", re.I)
_TT_URL  = re.compile(r"tiktok\.com/@([A-Za-z0-9_.]+)/?", re.I)
_AT_USER = re.compile(r"^@?([A-Za-z0-9_.]{1,30})$")


def _parse_input(text: str):
    """
    Retourne (platform, username) si reconnu, sinon (None, None).
    platform : "instagram" | "tiktok" | "ambiguous"
    """
    text = text.strip()

    m = _IG_URL.search(text)
    if m:
        return "instagram", m.group(1)

    m = _TT_URL.search(text)
    if m:
        return "tiktok", m.group(1)

    # Lien générique avec "instagram" dans l'URL
    if "instagram" in text.lower():
        m = _AT_USER.match(text.lstrip("https://www.instagram.com/").rstrip("/"))
        if m:
            return "instagram", m.group(1)

    # @username ou username simple → ambigu
    m = _AT_USER.match(text)
    if m:
        return "ambiguous", m.group(1)

    return None, None


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Analyse le message et affiche le menu approprié."""
    text = update.message.text or ""
    chat_id = update.effective_chat.id
    session = get_session(chat_id)

    # Si l'utilisateur est en cours de téléchargement, on ignore
    if session.downloading:
        await update.message.reply_text(
            "⏳ Un téléchargement est déjà en cours. Patiente un peu…"
        )
        return

    platform, username = _parse_input(text)

    if platform is None:
        await update.message.reply_text(
            "❓ Je n'ai pas reconnu ce lien ou ce nom d'utilisateur.\n\n"
            "Exemples valides :\n"
            "• `https://www.instagram.com/nasa/`\n"
            "• `https://www.tiktok.com/@nasa`\n"
            "• `@nasa`",
            parse_mode="Markdown",
        )
        return

    # Sauvegarde en session
    session.target_username = username
    session.target_url = text
    session.platform = platform if platform != "ambiguous" else None

    if platform == "instagram":
        logger.info("Instagram détecté – user=%s cible=%s", update.effective_user.id, username)
        await update.message.reply_text(
            f"📸 Profil Instagram détecté : *@{username}*\n\nQue veux-tu télécharger ?",
            parse_mode="Markdown",
            reply_markup=instagram_menu(username),
        )

    elif platform == "tiktok":
        logger.info("TikTok détecté – user=%s cible=%s", update.effective_user.id, username)
        await update.message.reply_text(
            f"🎵 Profil TikTok détecté : *@{username}*\n\nQue veux-tu télécharger ?",
            parse_mode="Markdown",
            reply_markup=tiktok_menu(username),
        )

    else:  # ambiguous
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("📸 Instagram", callback_data=f"platform:instagram:{username}"),
                InlineKeyboardButton("🎵 TikTok",    callback_data=f"platform:tiktok:{username}"),
            ],
            [InlineKeyboardButton("❌ Annuler", callback_data="cancel")],
        ])
        await update.message.reply_text(
            f"🤔 *@{username}* – de quelle plateforme s'agit-il ?",
            parse_mode="Markdown",
            reply_markup=keyboard,
        )
