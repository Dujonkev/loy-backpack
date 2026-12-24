"""Constantes de l'intégration Sac à dos LED (LOY SPACE)."""

from __future__ import annotations

DOMAIN = "loy_backpack"
MANUFACTURER = "Shenzhen Yanse Technology (LOY SPACE)"
MODEL = "LED Backpack 64×64"
DEFAULT_DEVICE_NAME = "LOY Backpack"

NAME_PREFIX = "YS"
SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000fff2-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000fff1-0000-1000-8000-00805f9b34fb"

# Options
CONF_DURATION = "duree"
CONF_TEXT_COLOR = "couleur_texte"
CONF_TITLE_COLOR = "couleur_titre"
CONF_ANIMATION = "animation"
CONF_ANIMATION_FILE = "fichier_animation"
# Empreinte de l'image choisie : signale un changement d'image sans changement de choix.
CONF_ANIMATION_ID = "empreinte_animation"
ANIMATION_ORIGINAL = "sac"
ANIMATION_FILE = "fichier"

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
ATTR_CAMERA = "camera_entity_id"
ATTR_DIRECTION = "direction"
ATTR_MESSAGES = "messages"
ATTR_PAGE_DURATION = "duree_page"
ATTR_WEATHER = "meteo"
ATTR_ENTITY = "entite"
ATTR_TEMPERATURE = "temperature"
ATTR_ICON = "icone"

SERVICE_SHOW_TEXT = "afficher_texte"
SERVICE_SHOW_IMAGE = "afficher_image"
SERVICE_SHOW_COLOR = "afficher_couleur"
SERVICE_SHOW_ICON = "afficher_icone"
SERVICE_CLEAR = "effacer"
SERVICE_TURN_SIGNAL = "clignotant"
SERVICE_ROTATION = "afficher_rotation"
SERVICE_WEATHER = "afficher_meteo"
SERVICE_COUNTDOWN = "compte_a_rebours"
ATTR_DATE = "date"
ATTR_EVENT = "evenement"

# Clignotant : s'arrête tout seul (au cas où on oublie de l'éteindre).
DEFAULT_SIGNAL_DURATION = 20

# Limites
MAX_IMAGE_FILE_BYTES = 10 * 1024 * 1024  # 10 Mo
MAX_TEXT_ENTITY_LENGTH = 255

# Carte Lovelace embarquée
CARD_URL_PATH = "/loy_backpack/loy-backpack-card.js"

# Après un envoi, on garde la connexion ouverte un moment (envois en rafale),
# puis on la libère pour que l'appli du téléphone puisse se connecter.
DISCONNECT_DELAY = 20
ACK_TIMEOUT = 3.0
CHUNK_DELAY = 0.1
