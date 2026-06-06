"""
Scraper TikTok utilisant `yt-dlp` (le moyen le plus fiable en 2024-2025).

yt-dlp supporte TikTok sans authentification pour les profils publics.
Il gère automatiquement :
  - Les vidéos classiques
  - Les slideshows photo (photo_mode)

Limitations :
  - Les profils privés sont inaccessibles.
  - TikTok change fréquemment son API → mettez yt-dlp à jour régulièrement.
  - Les fichiers > 50 Mo sont ignorés (limite Telegram).
"""

import asyncio
import json
import os
import tempfile
import time
from typing import List, Dict, Any

import yt_dlp

from scrapers.models import MediaItem
from utils.logger import setup_logger

logger = setup_logger(__name__)

_REQUEST_DELAY = float(os.getenv("TT_REQUEST_DELAY", "1.5"))
_MAX_ITEMS     = int(os.getenv("TT_MAX_ITEMS", "50"))
_MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 Mo (limite Telegram)


class TikTokScraper:
    """Scraper TikTok basé sur yt-dlp."""

    # ── API publique (async) ──────────────────────────────────────────────────

    async def get_videos(self, username: str) -> List[MediaItem]:
        """Récupère les URLs des vidéos d'un profil TikTok."""
        return await asyncio.get_event_loop().run_in_executor(
            None, self._fetch_items, username, "video"
        )

    async def get_photos(self, username: str) -> List[MediaItem]:
        """Récupère les URLs des photos (slideshows) d'un profil TikTok."""
        return await asyncio.get_event_loop().run_in_executor(
            None, self._fetch_items, username, "photo"
        )

    # ── Méthode synchrone ─────────────────────────────────────────────────────

    def _fetch_items(self, username: str, filter_type: str) -> List[MediaItem]:
        """
        Extrait les entrées d'un profil TikTok via yt-dlp.

        filter_type : "video" | "photo" | "all"
        """
        url = f"https://www.tiktok.com/@{username}"
        items: List[MediaItem] = []

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",   # n'extrait pas les fichiers, juste les métadonnées
            "playlistend": _MAX_ITEMS,
            "skip_download": True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            entries = info.get("entries", []) if info else []
            logger.info("TikTok @%s : %d entrées récupérées", username, len(entries))

            for entry in entries:
                if not entry:
                    continue

                entry_id = entry.get("id", "")

                # On ré-extrait chaque entrée individuellement pour obtenir les URLs directes
                try:
                    time.sleep(_REQUEST_DELAY)
                    entry_url = entry.get("url") or f"https://www.tiktok.com/@{username}/video/{entry_id}"
                    full_info = self._extract_single(entry_url)
                    if not full_info:
                        continue

                    media = _parse_tiktok_entry(full_info, filter_type)
                    items.extend(media)

                except Exception as exc:
                    logger.warning("Entrée TikTok %s ignorée : %s", entry_id, exc)

        except yt_dlp.utils.DownloadError as exc:
            logger.error("yt-dlp erreur TikTok @%s : %s", username, exc)
            raise RuntimeError(f"Impossible d'accéder au profil TikTok @{username} : {exc}") from exc
        except Exception as exc:
            logger.exception("Erreur TikTok scraping @%s : %s", username, exc)
            raise

        logger.info("TikTok @%s : %d médias après filtrage (%s)", username, len(items), filter_type)
        return items

    def _extract_single(self, entry_url: str) -> Dict[str, Any]:
        """Extrait les informations détaillées d'un post TikTok."""
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(entry_url, download=False)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _parse_tiktok_entry(info: Dict[str, Any], filter_type: str) -> List[MediaItem]:
    """
    Analyse un post TikTok et retourne une liste de MediaItem.

    TikTok "photo mode" = slideshow → plusieurs images dans `images` ou `formats` image.
    """
    items: List[MediaItem] = []

    if not info:
        return items

    title = (info.get("title") or "")[:200]

    # ── Détection slideshow photo ──────────────────────────────────────────────
    images = info.get("images")  # yt-dlp >= 2024.03 expose ce champ pour les slideshows

    if images:
        # C'est un slideshow photo
        if filter_type in ("photo", "all"):
            for img in images:
                img_url = img.get("url") if isinstance(img, dict) else img
                if img_url:
                    items.append(MediaItem(
                        url=img_url,
                        media_type="photo",
                        caption=title,
                        source="tiktok",
                        category="slideshow",
                    ))
        return items

    # ── Vidéo classique ────────────────────────────────────────────────────────
    if filter_type not in ("video", "all"):
        return items

    # Choisir le meilleur format ≤ 50 Mo
    best_url = _best_video_url(info)
    if best_url:
        items.append(MediaItem(
            url=best_url,
            media_type="video",
            caption=title,
            source="tiktok",
            category="video",
        ))

    return items


def _best_video_url(info: Dict[str, Any]) -> str:
    """Retourne l'URL du meilleur format vidéo ≤ 50 Mo."""
    formats = info.get("formats", [])

    # Trier par qualité décroissante
    video_formats = [
        f for f in formats
        if f.get("vcodec") not in (None, "none")
        and f.get("url")
    ]
    video_formats.sort(key=lambda f: f.get("height", 0) or 0, reverse=True)

    for fmt in video_formats:
        size = fmt.get("filesize") or fmt.get("filesize_approx") or 0
        if size == 0 or size <= _MAX_FILE_SIZE:
            return fmt["url"]

    # Fallback : URL directe
    return info.get("url", "")
