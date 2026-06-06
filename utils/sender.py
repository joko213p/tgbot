"""
Télécharge les médias depuis les URLs et les envoie dans Telegram.

Gestion :
  - Limite Telegram de 50 Mo par fichier
  - Délai entre les envois pour éviter le flood ban
  - Envoi par lots avec progression
  - Photos → send_photo, vidéos → send_video
"""

import asyncio
import os
import tempfile
from pathlib import Path
from typing import List
from urllib.parse import urlparse

import httpx

from scrapers.models import MediaItem
from utils.logger import setup_logger

logger = setup_logger(__name__)

_MAX_FILE_SIZE  = 50 * 1024 * 1024   # 50 Mo
_SEND_DELAY     = float(os.getenv("SEND_DELAY", "0.8"))  # secondes entre envois
_BATCH_SIZE     = int(os.getenv("BATCH_SIZE", "10"))      # médias par lot
_DOWNLOAD_TIMEOUT = 60                 # secondes


class MediaSender:
    """Envoie une liste de MediaItem vers un chat Telegram."""

    def __init__(self, bot, chat_id: int) -> None:
        self.bot = bot
        self.chat_id = chat_id

    async def send_media_list(self, media_list: List[MediaItem]) -> None:
        """Envoie tous les médias de la liste, par lots."""
        total = len(media_list)
        sent = 0
        failed = 0

        for i, item in enumerate(media_list, 1):
            try:
                await self._send_single(item)
                sent += 1
                logger.debug("Envoyé %d/%d", i, total)
            except Exception as exc:
                failed += 1
                logger.warning("Échec envoi %d/%d : %s", i, total, exc)

            # Progression tous les N médias
            if i % _BATCH_SIZE == 0:
                await self.bot.send_message(
                    self.chat_id,
                    f"📊 Progression : {i}/{total} traités…",
                )

            await asyncio.sleep(_SEND_DELAY)

        if failed:
            await self.bot.send_message(
                self.chat_id,
                f"⚠️ {failed} fichier(s) ignoré(s) (taille > 50 Mo ou erreur réseau).",
            )

    async def _send_single(self, item: MediaItem) -> None:
        """Télécharge et envoie un seul média."""
        # Tentative d'envoi direct par URL (évite le téléchargement local si possible)
        try:
            await self._send_by_url(item)
            return
        except Exception as exc:
            logger.debug("Envoi direct échoué (%s), téléchargement local…", exc)

        # Fallback : téléchargement local puis envoi
        await self._send_by_download(item)

    async def _send_by_url(self, item: MediaItem) -> None:
        """Essaie d'envoyer directement l'URL à Telegram (marche pour certains CDN)."""
        caption = item.caption or ""

        if item.media_type == "photo":
            await self.bot.send_photo(
                chat_id=self.chat_id,
                photo=item.url,
                caption=caption[:1024] if caption else None,
            )
        else:
            await self.bot.send_video(
                chat_id=self.chat_id,
                video=item.url,
                caption=caption[:1024] if caption else None,
                supports_streaming=True,
            )

    async def _send_by_download(self, item: MediaItem) -> None:
        """Télécharge le fichier localement puis l'envoie à Telegram."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = await _download_file(item.url, tmpdir)

            if not filepath:
                raise RuntimeError(f"Téléchargement impossible : {item.url}")

            file_size = os.path.getsize(filepath)
            if file_size > _MAX_FILE_SIZE:
                raise RuntimeError(
                    f"Fichier trop grand ({file_size // 1024 // 1024} Mo > 50 Mo) : {item.url}"
                )

            caption = (item.caption or "")[:1024] or None

            with open(filepath, "rb") as f:
                if item.media_type == "photo":
                    await self.bot.send_photo(
                        chat_id=self.chat_id,
                        photo=f,
                        caption=caption,
                    )
                else:
                    await self.bot.send_video(
                        chat_id=self.chat_id,
                        video=f,
                        caption=caption,
                        supports_streaming=True,
                    )


# ── Helpers ────────────────────────────────────────────────────────────────────

async def _download_file(url: str, directory: str) -> str:
    """
    Télécharge `url` dans `directory` et retourne le chemin local.
    Retourne une chaîne vide en cas d'échec.
    """
    try:
        parsed = urlparse(url)
        raw_name = Path(parsed.path).name or "media"
        # Nettoyage du nom de fichier
        safe_name = "".join(c for c in raw_name if c.isalnum() or c in "._-")[:64] or "media"
        dest = os.path.join(directory, safe_name)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }

        async with httpx.AsyncClient(timeout=_DOWNLOAD_TIMEOUT, follow_redirects=True) as client:
            async with client.stream("GET", url, headers=headers) as response:
                response.raise_for_status()
                with open(dest, "wb") as f:
                    async for chunk in response.aiter_bytes(chunk_size=1024 * 64):
                        f.write(chunk)

        return dest

    except Exception as exc:
        logger.warning("Échec téléchargement %s : %s", url, exc)
        return ""
