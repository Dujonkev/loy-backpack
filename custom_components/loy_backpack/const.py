"""Constantes de l'intégration Sac à dos LED (LOY SPACE)."""

DOMAIN = "loy_backpack"
MANUFACTURER = "Shenzhen Yanse Technology (LOY SPACE)"
MODEL = "Sac à dos LED 64×64"

NAME_PREFIX = "YS"
SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000fff2-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000fff1-0000-1000-8000-00805f9b34fb"

# Options
CONF_DURATION = "duree"
CONF_TEXT_COLOR = "couleur_texte"
CONF_TITLE_COLOR = "couleur_titre"

DEFAULT_DURATION = 30  # secondes ; 0 = le message reste affiché
DEFAULT_TEXT_COLOR = [255, 255, 255]
DEFAULT_TITLE_COLOR = [255, 200, 0]

# Service / attributs
ATTR_TEXT = "texte"
ATTR_TITLE = "titre"
ATTR_COLOR = "couleur"
ATTR_BACKGROUND = "couleur_fond"
ATTR_DURATION = "duree"
ATTR_SCROLL = "defilement"
ATTR_PATH = "chemin"
ATTR_DIRECTION = "direction"
ATTR_MESSAGES = "messages"
ATTR_PAGE_DURATION = "duree_page"

SERVICE_SHOW_TEXT = "afficher_texte"
SERVICE_SHOW_IMAGE = "afficher_image"
SERVICE_SHOW_COLOR = "afficher_couleur"
SERVICE_CLEAR = "effacer"
SERVICE_TURN_SIGNAL = "clignotant"
SERVICE_ROTATION = "afficher_rotation"
SERVICE_WEATHER = "afficher_meteo"
ATTR_WEATHER = "meteo"
ATTR_ENTITY = "entite"
ATTR_TEMPERATURE = "temperature"

# Clignotant : s'arrête tout seul (au cas où on oublie de l'éteindre).
DEFAULT_SIGNAL_DURATION = 20

# Après un envoi, on garde la connexion ouverte un moment (envois en rafale),
# puis on la libère pour que l'appli du téléphone puisse se connecter.
DISCONNECT_DELAY = 20
ACK_TIMEOUT = 3.0
CHUNK_DELAY = 0.1
