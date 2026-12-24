"""Gestionnaire et cache d'icônes Tkinter pour BiblioDesk."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageTk

from config import ASSETS_DIR, ICONS_DIR
from utils.assets_generator import ensure_assets


class IconManager:
    """Charge et met en cache les icônes PNG et photos de profil circulaires."""

    _cache: dict[str, ImageTk.PhotoImage] = {}
    _initialized: bool = False

    @classmethod
    def init_assets(cls) -> None:
        if not cls._initialized:
            ensure_assets()
            cls._initialized = True

    @classmethod
    def get_icon(cls, filename: str) -> Optional[ImageTk.PhotoImage]:
        cls.init_assets()
        if filename in cls._cache:
            return cls._cache[filename]
        path = ICONS_DIR / filename
        if not path.exists():
            return None
        img = Image.open(path).convert("RGBA")
        photo = ImageTk.PhotoImage(img)
        cls._cache[filename] = photo
        return photo

    @classmethod
    def get_logo(cls, width: Optional[int] = None) -> Optional[ImageTk.PhotoImage]:
        cls.init_assets()
        key = f"__logo_{width}"
        if key in cls._cache:
            return cls._cache[key]
        path = ASSETS_DIR / "logo.png"
        if not path.exists():
            return None
        img = Image.open(path).convert("RGBA")
        if width and img.width != width:
            ratio = width / img.width
            img = img.resize((width, int(img.height * ratio)), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(img)
        cls._cache[key] = photo
        return photo

    @classmethod
    def load_avatar(cls, photo_path: Optional[str], size: int = 112) -> ImageTk.PhotoImage:
        """Charge une photo de profil rognée en cercle, ou l'avatar par défaut."""
        cls.init_assets()
        key = f"avatar::{photo_path or 'default'}::{size}"
        if photo_path and Path(photo_path).exists():
            try:
                img = Image.open(photo_path).convert("RGBA")
                # Recadrage carré centré
                min_side = min(img.width, img.height)
                left = (img.width - min_side) // 2
                top = (img.height - min_side) // 2
                img = img.crop((left, top, left + min_side, top + min_side))
                img = img.resize((size, size), Image.Resampling.LANCZOS)

                mask = Image.new("L", (size, size), 0)
                draw = ImageDraw.Draw(mask)
                draw.ellipse((0, 0, size - 1, size - 1), fill=255)
                circular = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                circular.paste(img, (0, 0), mask)
                tk_img = ImageTk.PhotoImage(circular)
                cls._cache[key] = tk_img
                return tk_img
            except OSError:
                pass

        default_name = "avatar_sm.png" if size <= 36 else "avatar_default.png"
        fallback = cls.get_icon(default_name)
        if fallback is not None:
            return fallback
        blank = Image.new("RGBA", (size, size), (220, 231, 242, 255))
        tk_blank = ImageTk.PhotoImage(blank)
        cls._cache[key] = tk_blank
        return tk_blank
