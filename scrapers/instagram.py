"""
Scraper Instagram utilisant la bibliothèque `instaloader`.

Authentification :
  Les variables d'environnement INSTAGRAM_USERNAME et INSTAGRAM_PASSWORD
  permettent d'accéder aux profils privés (si suivis) et aux stories.

Limitations :
  - Les profils privés non suivis sont inaccessibles.
  - Instagram peut bloquer les requêtes trop rapides → délais intégrés.
  - Les Reels sont filtrés automatiquement.
"""

import asyncio
import os
import tempfile
import time
from pathlib import Path
from typing import List, Optional

import instaloader
from instaloader import Instaloader, Profile, Post, StoryItem, Highlight

from scrapers.models import MediaItem
from utils.logger import setup_logger

logger = setup_logger(__name__)

# Délai entre requêtes (secondes) pour éviter le ban
_REQUEST_DELAY = float(os.getenv("IG_REQUEST_DELAY", "2.0"))
# Nombre maximum de posts à récupérer (0 = illimité)
_MAX_POSTS = int(os.getenv("IG_MAX_POSTS", "50"))


class InstagramScraper:
    """Wrapper async autour d'instaloader."""

    def __init__(self) -> None:
        self._loader: Optional[Instaloader] = None

    # ── Initialisation / Authentification ─────────────────────────────────────

    def _get_loader(self) -> Instaloader:
        """Retourne une instance Instaloader, authentifiée si possible."""
        if self._loader is not None:
            return self._loader

        loader = Instaloader(
            download_pictures=False,
            download_videos=False,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
            quiet=True,
        )

        username = os.getenv("INSTAGRAM_USERNAME")
        password = os.getenv("INSTAGRAM_PASSWORD")

        if username and password:
            try:
                logger.info("Connexion Instagram avec le compte @%s…", username)
                loader.login(username, password)
                logger.info("Connexion Instagram réussie.")
            except Exception as exc:
                logger.warning("Échec de connexion Instagram : %s", exc)
        else:
            logger.info("Mode anonyme Instagram (stories/privés inaccessibles).")

        self._loader = loader
        return loader

    # ── API publique (async) ──────────────────────────────────────────────────

    async def get_photos(self, username: str) -> List[MediaItem]:
        """Télécharge les URLs des photos de posts (hors Reels)."""
        return await asyncio.get_event_loop().run_in_executor(
            None, self._fetch_photos, username
        )

    async def get_stories(self, username: str) -> List[MediaItem]:
        """Télécharge les URLs des stories actives."""
        return await asyncio.get_event_loop().run_in_executor(
            None, self._fetch_stories, username
        )

    async def get_highlights(self, username: str) -> List[MediaItem]:
        """Télécharge les URLs des stories à la une (Highlights)."""
        return await asyncio.get_event_loop().run_in_executor(
            None, self._fetch_highlights, username
        )

    # ── Méthodes synchrones (exécutées dans un thread) ────────────────────────

    def _fetch_photos(self, username: str) -> List[MediaItem]:
        loader = self._get_loader()
        items: List[MediaItem] = []

        try:
            profile = Profile.from_username(loader.context, username)
            count = 0

            for post in profile.get_posts():
                if _MAX_POSTS and count >= _MAX_POSTS:
                    break

                # Filtrer les Reels (is_video + typename == GraphVideo sans is_pinned)
                if _is_reel(post):
                    logger.debug("Post %s ignoré (Reel)", post.shortcode)
                    continue

                items.extend(_extract_post_media(post))
                count += 1
                time.sleep(_REQUEST_DELAY)

            logger.info("Instagram photos : %d médias pour @%s", len(items), username)

        except instaloader.exceptions.ProfileNotExistsException:
            logger.warning("Profil Instagram @%s introuvable.", username)
        except instaloader.exceptions.LoginRequiredException:
            logger.warning("Login requis pour @%s.", username)
        except Exception as exc:
            logger.exception("Erreur get_photos @%s : %s", username, exc)
            raise

        return items

    def _fetch_stories(self, username: str) -> List[MediaItem]:
        loader = self._get_loader()
        items: List[MediaItem] = []

        try:
            profile = Profile.from_username(loader.context, username)

            for story in loader.get_stories(userids=[profile.userid]):
                for item in story.get_items():
                    items.append(_story_item_to_media(item))
                    time.sleep(_REQUEST_DELAY / 2)

            logger.info("Instagram stories : %d médias pour @%s", len(items), username)

        except instaloader.exceptions.LoginRequiredException:
            logger.warning("Stories inaccessibles sans login pour @%s.", username)
        except Exception as exc:
            logger.exception("Erreur get_stories @%s : %s", username, exc)
            raise

        return items

    def _fetch_highlights(self, username: str) -> List[MediaItem]:
        loader = self._get_loader()
        items: List[MediaItem] = []

        try:
            profile = Profile.from_username(loader.context, username)

            for highlight in loader.get_highlights(profile):
                for item in highlight.get_items():
                    items.append(_story_item_to_media(item, category="highlight"))
                    time.sleep(_REQUEST_DELAY / 2)

            logger.info("Instagram highlights : %d médias pour @%s", len(items), username)

        except instaloader.exceptions.LoginRequiredException:
            logger.warning("Highlights inaccessibles sans login pour @%s.", username)
        except Exception as exc:
            logger.exception("Erreur get_highlights @%s : %s", username, exc)
            raise

        return items


# ── Helpers ────────────────────────────────────────────────────────────────────

def _is_reel(post: Post) -> bool:
    """Retourne True si le post est un Reel (vidéo courte verticale)."""
    # instaloader expose `post.is_video` ; les Reels ont typename "GraphVideo"
    # et leur URL contient souvent "/reel/" ou product_type == "clips"
    try:
        if post.is_video:
            # Vérification via product_type si disponible
            node = post._node  # pylint: disable=protected-access
            pt = node.get("product_type", "")
            if pt in ("clips", "igtv"):
                return True
            # Fallback : vérif via l'URL du shortcode dans la page
        return False
    except Exception:
        return False


def _extract_post_media(post: Post) -> List[MediaItem]:
    """Extrait les URLs des médias d'un post (simple ou carrousel)."""
    items: List[MediaItem] = []
    caption = (post.caption or "")[:200]

    if post.typename == "GraphSidecar":
        # Carrousel
        for node in post.get_sidecar_nodes():
            if node.is_video:
                items.append(MediaItem(
                    url=node.video_url,
                    media_type="video",
                    caption=caption,
                    source="instagram",
                    category="post",
                ))
            else:
                items.append(MediaItem(
                    url=node.display_url,
                    media_type="photo",
                    caption=caption,
                    source="instagram",
                    category="post",
                ))
    elif post.is_video:
        items.append(MediaItem(
            url=post.video_url,
            media_type="video",
            caption=caption,
            source="instagram",
            category="post",
        ))
    else:
        items.append(MediaItem(
            url=post.url,
            media_type="photo",
            caption=caption,
            source="instagram",
            category="post",
        ))

    return items


def _story_item_to_media(item: StoryItem, category: str = "story") -> MediaItem:
    """Convertit un StoryItem en MediaItem."""
    if item.is_video:
        return MediaItem(
            url=item.video_url,
            media_type="video",
            source="instagram",
            category=category,
        )
    return MediaItem(
        url=item.url,
        media_type="photo",
        source="instagram",
        category=category,
    )
