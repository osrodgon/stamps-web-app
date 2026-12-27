"""Shared UI sizing and spacing constants."""

# --- Button Dimensions ---
BUTTON_HEIGHT: int = 40
BUTTON_TEXT_SIZE: int = 14
BUTTON_BORDER_RADIUS: int = 4
ICON_BUTTON_SIZE: int = 40
ICON_BUTTON_ICON_RATIO: float = 0.6

# --- Icon Sizes ---
ICON_SIZE_SMALL: int = 20
ICON_SIZE_MEDIUM: int = 24
ICON_SIZE_LARGE: int = 48

# --- Font Sizes ---
FONT_SIZE_XS: int = 12
FONT_SIZE_DEFAULT: int = 14
FONT_SIZE_SMALL_HEADING: int = 16
FONT_SIZE_HEADING: int = 24
FONT_SIZE_XLARGE: int = 32

# --- Label Faces ---
#: Labels wear small capitals, and only a font can do that in Flet: these are the
#: families whose lower case is already written as small capitals (see
#: `assets/fonts/README.md`). A capital keeps its size, the rest of the word rises.
FONT_FAMILY_SMALL_CAPS: str = "Roboto-SmallCaps"
FONT_FAMILY_SMALL_CAPS_BOLD: str = "Roboto-SmallCaps-Bold"
#: Small capitals read tighter than capitals: the tracking that separates caps is
#: too much air here.
LABEL_LETTER_SPACING: float = 0.3

# --- Card / Surface ---
CARD_PADDING: int = 20
CARD_BORDER_RADIUS: int = 8
CARD_ELEVATION: int = 1
CARD_SPACING: int = 15
CARD_SHADOW_BLUR: int = 15
CARD_SHADOW_OPACITY: float = 0.2
#: The subtle shadow of the collection screens' cards, as the mockups draw it.
SOFT_SHADOW_BLUR: int = 4
SOFT_SHADOW_OPACITY: float = 0.10

# --- Layout ---
HEADER_HEIGHT: int = 80
#: Compact header height on phones; tablet uses ``HEADER_HEIGHT_TABLET``.
HEADER_HEIGHT_PHONE: int = 56
HEADER_HEIGHT_TABLET: int = 64
DRAWER_WIDTH: int = 300
DRAWER_ANIMATION_DURATION: int = 300
STANDARD_PADDING: int = 10
PAGE_PADDING: int = 24
#: Page padding on phones and tablets; desktop keeps ``PAGE_PADDING``.
PAGE_PADDING_PHONE: int = 12
PAGE_PADDING_TABLET: int = 16
#: Minimum touch target for controls on phones and tablets.
TOUCH_TARGET: int = 44
#: Inset margin for dialogs on phones.
DIALOG_MARGIN: int = 8
TABLE_HEADER_HEIGHT: int = 50
CHEVRON_CONTAINER_SIZE: int = 24
STAMP_THUMBNAIL_SIZE: int = 160

# --- Year Range Slider ---
SLIDER_CANVAS_HEIGHT: int = 36
SLIDER_TRACK_HEIGHT: int = 3
SLIDER_THUMB_RADIUS: int = 6
SLIDER_DEFAULT_MIN_YEAR: int = 1850

# --- Stamps ---
STAMP_ACTION_ICON_SIZE: int = 20
ISSUE_ACTION_ICON_SIZE: int = 24
STAMP_ADD_ICON_SIZE: int = 48
DIALOG_WIDTH: int = 1000
DIALOG_IMAGE_MAX_HEIGHT: int = 280

# --- Timing ---
DEBOUNCE_DELAY: float = 0.3
NOTIFICATION_DURATION: int = 2000
#: Throttling (ms) for scroll events sent to the server. Flet's default is
#: 10 ms; on phones that floods the websocket and the 0.5-CPU server.
SCROLL_EVENT_INTERVAL: int = 150
