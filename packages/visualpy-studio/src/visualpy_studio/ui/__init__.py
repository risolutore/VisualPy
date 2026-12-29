"""UI design system (vector icons, splash screen, and modern IDE stylesheet) for VisualPy Studio."""

from visualpy_studio.ui.icons import studio_icon
from visualpy_studio.ui.splash import VisualPySplashScreen
from visualpy_studio.ui.studio_theme import apply_studio_ide_theme

__all__ = ["VisualPySplashScreen", "apply_studio_ide_theme", "studio_icon"]
