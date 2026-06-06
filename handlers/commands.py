"""
Handlers pour les commandes /start et /help.
"""

from telegram import Update
from telegram.ext import ContextTypes

from bot.state import reset_session
from utils.logger import setup_logger

logger = setup_logger(__name__)

_WELCOME = """
👋 *Bienvenue sur le bot Downloader Instagram & TikTok !*

Envoie-moi simplement un lien ou un nom d'utilisateur :

📸 *Instagram*
• `https://www.instagram.com/nomutilisateur/`
• `@nomutilisateur` ou juste `nomutilisateur`

🎵 *TikTok*
• `https://www.tiktok.com/@nomutilisateur`
• `@nomutilisateur` (le bot demandera la plateforme)

Je te proposerai ensuite un menu pour choisir quoi télécharger.

Tape /help pour plus d'informations.
"""

_HELP = """
ℹ️ *Aide – Bot Downloader*

*Commandes disponibles :*
• /start – Message de bienvenue
• /help  – Ce message d'aide

*Fonctionnalités Instagram :*
• 📸 Photos des posts (hors Reels)
• 📖 Stories actives
• ⭐ Highlights (stories à la une)
• 📦 Tout télécharger (sans Reels)

*Fonctionnalités TikTok :*
• 🎬 Télécharger toutes les vidéos
• 🖼️ Télécharger toutes les photos (slideshows)
• 📦 Tout télécharger

*Limitations connues :*
• Les profils Instagram *privés* nécessitent que le compte configuré les suive.
• Telegram limite les fichiers à *50 Mo* par message (les vidéos lourdes sont ignorées).
• TikTok et Instagram peuvent bloquer les requêtes intensives — le bot respecte des délais.
• Les Reels Instagram sont *volontairement exclus*.

*Variables d'environnement à configurer :*
`TELEGRAM_TOKEN`, `INSTAGRAM_USERNAME`, `INSTAGRAM_PASSWORD`
"""


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler /start."""
    reset_session(update.effective_chat.id)
    await update.message.reply_text(_WELCOME, parse_mode="Markdown")
    logger.info("Commande /start – user=%s", update.effective_user.id)


async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handler /help."""
    await update.message.reply_text(_HELP, parse_mode="Markdown")
    logger.info("Commande /help – user=%s", update.effective_user.id)
