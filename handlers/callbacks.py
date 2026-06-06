"""
Handler pour les callbacks des boutons inline.
Routing : ig:* → scraper Instagram | tt:* → scraper TikTok
"""

import asyncio
from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards import instagram_menu, tiktok_menu
from bot.state import get_session, reset_session
from scrapers.instagram import InstagramScraper
from scrapers.tiktok import TikTokScraper
from utils.sender import MediaSender
from utils.logger import setup_logger

logger = setup_logger(__name__)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Dispatch les callbacks des boutons inline."""
    query = update.callback_query
    await query.answer()

    data = query.data or ""
    chat_id = update.effective_chat.id
    session = get_session(chat_id)

    # ── Annulation ────────────────────────────────────────────────────────────
    if data == "cancel":
        reset_session(chat_id)
        await query.edit_message_text("✅ Annulé.")
        return

    # ── Choix de plateforme (username ambigu) ─────────────────────────────────
    if data.startswith("platform:"):
        _, platform, username = data.split(":", 2)
        session.platform = platform
        session.target_username = username
        menu = instagram_menu(username) if platform == "instagram" else tiktok_menu(username)
        label = "📸 Instagram" if platform == "instagram" else "🎵 TikTok"
        await query.edit_message_text(
            f"{label} – *@{username}*\n\nQue veux-tu télécharger ?",
            parse_mode="Markdown",
            reply_markup=menu,
        )
        return

    # ── Vérification anti-double-clic ─────────────────────────────────────────
    if session.downloading:
        await query.answer("⏳ Téléchargement déjà en cours…", show_alert=True)
        return

    # ── Instagram ─────────────────────────────────────────────────────────────
    if data.startswith("ig:"):
        _, action, username = data.split(":", 2)
        session.downloading = True
        await query.edit_message_text(
            f"⏳ Téléchargement Instagram en cours pour *@{username}*…\n"
            f"_(action : {action})_",
            parse_mode="Markdown",
        )
        try:
            await _run_instagram(chat_id, username, action, context)
        finally:
            session.downloading = False
        return

    # ── TikTok ────────────────────────────────────────────────────────────────
    if data.startswith("tt:"):
        _, action, username = data.split(":", 2)
        session.downloading = True
        await query.edit_message_text(
            f"⏳ Téléchargement TikTok en cours pour *@{username}*…\n"
            f"_(action : {action})_",
            parse_mode="Markdown",
        )
        try:
            await _run_tiktok(chat_id, username, action, context)
        finally:
            session.downloading = False
        return

    # Callback inconnu
    logger.warning("Callback inconnu : %s", data)
    await query.edit_message_text("❓ Action inconnue.")


# ── Sous-routines ──────────────────────────────────────────────────────────────

async def _run_instagram(chat_id: int, username: str, action: str, context) -> None:
    """Lance le scraping Instagram et envoie les médias."""
    sender = MediaSender(context.bot, chat_id)
    scraper = InstagramScraper()

    try:
        if action == "photos":
            media_list = await scraper.get_photos(username)
        elif action == "stories":
            media_list = await scraper.get_stories(username)
        elif action == "highlights":
            media_list = await scraper.get_highlights(username)
        elif action == "all":
            photos     = await scraper.get_photos(username)
            stories    = await scraper.get_stories(username)
            highlights = await scraper.get_highlights(username)
            media_list = photos + stories + highlights
        else:
            await context.bot.send_message(chat_id, "❓ Action inconnue.")
            return

        if not media_list:
            await context.bot.send_message(chat_id, "📭 Aucun média trouvé (profil privé ou vide).")
            return

        await context.bot.send_message(
            chat_id, f"📤 Envoi de {len(media_list)} fichier(s)…"
        )
        await sender.send_media_list(media_list)
        await context.bot.send_message(chat_id, "✅ Téléchargement terminé !")

    except Exception as exc:
        logger.exception("Erreur Instagram scraping : %s", exc)
        await context.bot.send_message(
            chat_id,
            f"❌ Erreur lors du téléchargement Instagram :\n`{exc}`\n\n"
            "Vérifie que le profil est public ou que tes identifiants sont configurés.",
            parse_mode="Markdown",
        )


async def _run_tiktok(chat_id: int, username: str, action: str, context) -> None:
    """Lance le scraping TikTok et envoie les médias."""
    sender = MediaSender(context.bot, chat_id)
    scraper = TikTokScraper()

    try:
        if action == "videos":
            media_list = await scraper.get_videos(username)
        elif action == "photos":
            media_list = await scraper.get_photos(username)
        elif action == "all":
            videos = await scraper.get_videos(username)
            photos = await scraper.get_photos(username)
            media_list = videos + photos
        else:
            await context.bot.send_message(chat_id, "❓ Action inconnue.")
            return

        if not media_list:
            await context.bot.send_message(chat_id, "📭 Aucun média trouvé.")
            return

        await context.bot.send_message(
            chat_id, f"📤 Envoi de {len(media_list)} fichier(s)…"
        )
        await sender.send_media_list(media_list)
        await context.bot.send_message(chat_id, "✅ Téléchargement terminé !")

    except Exception as exc:
        logger.exception("Erreur TikTok scraping : %s", exc)
        await context.bot.send_message(
            chat_id,
            f"❌ Erreur lors du téléchargement TikTok :\n`{exc}`",
            parse_mode="Markdown",
        )
