<p align="center"><img src="logo.png" width="800" alt="Sac à dos LED pour Home Assistant"></p>

<h1 align="center">🎒 Sac à dos LED (LOY SPACE) pour Home Assistant</h1>

<p align="center">
  <b>Tes notifications Home Assistant affichées sur l'écran 64×64 de ton sac à dos LED.</b><br>
  Texte, images et GIF, météo, clignotants pour le scooter, mode livraison, tout en Bluetooth local.
</p>

<p align="center">
  <a href="https://github.com/Dujonkev/loy-backpack/releases/latest"><img src="https://img.shields.io/github/v/release/Dujonkev/loy-backpack?label=version" alt="Dernière version"></a>
  <img src="https://img.shields.io/badge/Marketplace-ajout%20par%20lien-41BDF5.svg" alt="Marketplace : ajout par lien">
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.6%2B-blue.svg" alt="Home Assistant 2025.6+">
  <a href="https://github.com/Dujonkev/loy-backpack/actions/workflows/validate.yaml"><img src="https://github.com/Dujonkev/loy-backpack/actions/workflows/validate.yaml/badge.svg" alt="Validation"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Dujonkev/loy-backpack" alt="Licence MIT"></a>
</p>

Compatible avec les sacs pilotés par l'appli **LOY SPACE** : Nyan Gear, LOY Bags, Gelrova, KWQ, Welaso, HypeBrother… (tous fabriqués par Shenzhen Yanse Technology). Aucun cloud : tout passe par l'adaptateur Bluetooth de Home Assistant ou par un proxy Bluetooth ESPHome.


<p align="center"><img src="docs/apercu.png" alt="Aperçu" width="900"></p>

## Sommaire

- [Démarrage rapide](#-démarrage-rapide)
- [Fonctionnalités](#-fonctionnalités)
- [Entités](#-entités)
- [Actions](#️-actions)
- [Exemples](#-exemples)
- [Carte prête à l'emploi](#-carte-prête-à-lemploi)
- [Blueprints](#-blueprints)
- [Réglages](#️-réglages)
- [Limites et dépannage](#️-limites-et-dépannage)

## 🚀 Démarrage rapide

1. **Installer** depuis le Marketplace, puis redémarrer Home Assistant :

   **Paramètres → Marketplace → Ajouter grâce à un lien** → collez `https://github.com/Dujonkev/loy-backpack` → **Ajouter**, installez **Sac à dos LED (LOY SPACE)**.

   *(Installation manuelle : copier `custom_components/loy_backpack` dans `/config/custom_components/`.)*

2. **Allumer le sac** (batterie branchée) et **fermer l'appli LOY SPACE** : le sac n'accepte qu'une connexion à la fois.

3. Le sac est **découvert automatiquement** (son nom Bluetooth commence par « YS »). Sinon :

   [![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=loy_backpack)

4. Envoyer un premier message :

   ```yaml
   action: notify.send_message
   target:
     entity_id: notify.ys0000000000_ecran
   data:
     message: Salut !
   ```

Prérequis : Home Assistant **2025.6 ou ultérieur** et un adaptateur ou proxy Bluetooth à portée du sac.

## ✨ Fonctionnalités

| | |
| --- | --- |
| 💬 **Notifications** | Chaque notification Home Assistant s'affiche sur le sac, avec un titre en jaune en option. |
| 🔤 **Texte lisible** | Texte court en grand et centré; texte long découpé en pages (toutes les 2,5 s) ou défilant. Accents français pris en charge. |
| 🖼️ **Images, GIF et caméras** | PNG (avec transparence), JPG, GIF animé ou capture directe d'une entité `camera.*`, redimensionnés en 64×64. |
| 🎨 **Icônes pixel-art** | 12 icônes 64×64 intégrées (`heart`, `warning`, `battery`, `bike`, `stop`, `coffee`, `check`, `smile`, `tree`, `gift`, `snowflake`, `star`) avec couleur personnalisable. |
| 📺 **Aperçu en direct** | Entité `image` affichant en temps réel le dernier GIF envoyé sur le sac, accompagnée d'une carte Lovelace dédiée (`custom:loy-backpack-card`). |
| 🌦️ **Météo** | Pictogramme (soleil, pluie, orage, neige…) et température (°C ou °F) à partir d'une entité `weather`. |
| 🔁 **Rotation** | Plusieurs messages qui s'enchaînent en boucle, envoyés en une fois. |
| 🛵 **Clignotants** | Gauche, droite et feux de détresse pendant 20 s : pratique depuis une montre ou un bouton au guidon. |
| 🍣 **Mode livraison** | Un sushi avec « Livraison », puis l'heure mise à jour chaque minute. |
| ⌨️ **Message libre** | Tape un message dans le tableau de bord, il s'affiche sur le sac. |
| ⏱️ **Retour automatique** | Après la durée choisie (30 s par défaut), le sac reprend son animation d'origine, ou celle que tu as choisie. |
| 🖼️ **Animation par défaut** | Ton image, ton GIF ou une icône intégrée à la place de l'animation d'origine, à choisir dans les réglages. |

## 🧩 Entités

| Entité | Rôle |
|---|---|
| `notify.…_ecran` | Cible des notifications et des actions `loy_backpack.*` |
| `image.…_apercu_de_l_ecran` | Aperçu en direct 64×64 du dernier GIF envoyé sur le sac |
| `text.…_message` | Message à afficher (vide = animation d'origine) |
| `switch.…_mode_livraison` | Mode livraison (sushi + heure) |
| `button.…_clignotant_gauche` / `…_clignotant_droite` / `…_feux_de_detresse` | Clignotants pendant 20 s |
| `button.…_remettre_l_animation` | Efface le message et remet l'animation d'origine |
| `binary_sensor.…_a_portee` | Diagnostic : allumé quand un adaptateur ou un proxy voit le sac |
| `sensor.…_force_du_signal` | Diagnostic : puissance du signal Bluetooth (RSSI en dBm) |
| `sensor.…_vu_pour_la_derniere_fois` | Diagnostic : horodatage de la dernière annonce Bluetooth |
| `sensor.…_duree_du_dernier_transfert` | Diagnostic : durée du dernier transfert BLE (en secondes) |

## 🛠️ Actions

Toutes ciblent l'entité `notify.…_ecran` du sac.

| Action | Champs principaux |
| --- | --- |
| `loy_backpack.afficher_texte` | `texte`, `titre`, `couleur`, `couleur_fond`, `duree`, `defilement` |
| `loy_backpack.afficher_image` | `chemin` (PNG, JPG, GIF animé dans un dossier autorisé) ou `camera_entity_id` (`camera.*`), `duree` |
| `loy_backpack.afficher_couleur` | `couleur`, `duree` : remplit l'écran d'une couleur |
| `loy_backpack.afficher_icone` | `icone` (`heart`, `warning`, `battery`, `bike`, `stop`, `coffee`, `check`, `smile`, `tree`, `gift`, `snowflake`, `star`), `couleur`, `duree` |
| `loy_backpack.compte_a_rebours` | `date`, `evenement`, `couleur`, `duree` : affiche « J-3 » et le nom de l'événement |
| `loy_backpack.afficher_rotation` | `messages` (liste), `duree_page` |
| `loy_backpack.afficher_meteo` | `entite` (`weather.…`), `texte`, `duree` |
| `loy_backpack.clignotant` | `direction` : `gauche`, `droite` ou `detresse` |
| `loy_backpack.effacer` | remet l'animation d'origine |

`duree` est en secondes; `0` laisse le message affiché.

## 💡 Exemples

<details open>
<summary>Notification simple</summary>

```yaml
action: notify.send_message
target:
  entity_id: notify.ys0000000000_ecran
data:
  title: Livraison
  message: Commande prête !
```
</details>

<details>
<summary>Texte rouge défilant qui reste 2 minutes</summary>

```yaml
action: loy_backpack.afficher_texte
target:
  entity_id: notify.ys0000000000_ecran
data:
  texte: Scooter à 12 %, pense à le recharger
  titre: Batterie
  couleur: [255, 0, 0]
  duree: 120
  defilement: true
```
</details>

<details>
<summary>Image, GIF animé ou capture de caméra</summary>

```yaml
action: loy_backpack.afficher_image
target:
  entity_id: notify.ys0000000000_ecran
data:
  chemin: /config/www/sac/logo.gif
  duree: 0
```

```yaml
action: loy_backpack.afficher_image
target:
  entity_id: notify.ys0000000000_ecran
data:
  camera_entity_id: camera.front_door
  duree: 30
```
</details>

<details>
<summary>Icône pixel-art intégrée</summary>

```yaml
action: loy_backpack.afficher_icone
target:
  entity_id: notify.ys0000000000_ecran
data:
  icone: heart
  duree: 30
```
</details>

<details>
<summary>Plusieurs messages en boucle</summary>

```yaml
action: loy_backpack.afficher_rotation
target:
  entity_id: notify.ys0000000000_ecran
data:
  messages:
    - "Bus 7 | dans 4 min"
    - "{{ now().strftime('%H:%M') }}"
    - "Livraison | Commande prête"
  duree_page: 4
```
</details>

<details>
<summary>Météo avec pictogramme</summary>

```yaml
action: loy_backpack.afficher_meteo
target:
  entity_id: notify.ys0000000000_ecran
data:
  entite: weather.home
  texte: Maison
  duree: 30
```
</details>

<details>
<summary>Clignotant à gauche</summary>

```yaml
action: loy_backpack.clignotant
target:
  entity_id: notify.ys0000000000_ecran
data:
  direction: gauche   # ou droite, detresse
```
</details>

<details>
<summary>N'envoyer que si le sac est à portée</summary>

```yaml
conditions:
  - condition: state
    entity_id: binary_sensor.ys0000000000_a_portee
    state: "on"
```
</details>

Remplacez `ys0000000000` par l'identifiant de votre sac (visible dans le nom de ses entités).

## 🎨 Carte prête à l'emploi

### Carte Lovelace intégrée (`custom:loy-backpack-card`)

<p align="center"><img src="docs/carte.png" alt="Carte Sac à dos LED, thèmes clair et sombre" width="720"></p>

L'intégration enregistre automatiquement une carte dédiée avec aperçu en direct 64×64, saisie rapide de message + sélecteur de couleur, boutons de clignotants, raccourcis d'icônes pixel-art et bouton d'effacement :

```yaml
type: custom:loy-backpack-card
entity: notify.ys0000000000_ecran
title: LOY Backpack
```

### Alternative en cartes natives

Uniquement des cartes natives : **Tableau de bord → ✏️ Modifier → + Ajouter une carte → Manuel**, puis collez le YAML (aussi dans [`examples/carte-dashboard.yaml`](examples/carte-dashboard.yaml)). Elle regroupe la portée, le mode livraison, les clignotants, le message libre et trois messages rapides.

<details>
<summary>Afficher le YAML de la carte</summary>

```yaml
# Carte « Sac à dos LED » prête à l'emploi (cartes natives de Home Assistant uniquement).
# Remplace « ys0000000000 » par l'identifiant de ton sac (visible dans le nom des entités).
# Champ « Message » : tape le texte puis Entrée pour l'afficher ; vide = animation d'origine.
type: vertical-stack
cards:
  - type: heading
    heading: Sac à dos LED
    icon: mdi:bag-personal
    badges:
      - type: entity
        entity: binary_sensor.ys0000000000_a_portee
        show_state: true
  - type: tile
    entity: switch.ys0000000000_mode_livraison
    name: Mode livraison
    color: deep-orange
    features_position: inline
    features:
      - type: toggle
  - type: grid
    columns: 3
    square: false
    cards:
      - type: button
        entity: button.ys0000000000_clignotant_gauche
        name: Gauche
        icon: mdi:arrow-left-bold
        icon_height: 40px
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ys0000000000_clignotant_gauche
      - type: button
        entity: button.ys0000000000_feux_de_detresse
        name: Détresse
        icon: mdi:hazard-lights
        icon_height: 40px
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ys0000000000_feux_de_detresse
      - type: button
        entity: button.ys0000000000_clignotant_droite
        name: Droite
        icon: mdi:arrow-right-bold
        icon_height: 40px
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ys0000000000_clignotant_droite
  - type: entities
    entities:
      - entity: text.ys0000000000_message
        name: Message
  - type: grid
    columns: 3
    square: false
    cards:
      - type: button
        name: J'arrive
        icon: mdi:moped
        tap_action:
          action: perform-action
          perform_action: loy_backpack.afficher_texte
          target:
            entity_id: notify.ys0000000000_ecran
          data:
            texte: J'arrive !
            couleur: [0, 200, 255]
            duree: 60
      - type: button
        name: Merci
        icon: mdi:heart
        tap_action:
          action: perform-action
          perform_action: loy_backpack.afficher_texte
          target:
            entity_id: notify.ys0000000000_ecran
          data:
            texte: Merci !
            couleur: [255, 80, 120]
            duree: 60
      - type: button
        name: Animation
        icon: mdi:restore
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ys0000000000_remettre_l_animation
```

</details>

## 🤖 Blueprints

| Blueprint | Rôle | Importer |
| --- | --- | --- |
| 🔔 **Afficher un changement d'état** | Message (modèle Jinja, couleur, durée) quand une entité change : colis livré, porte ouverte, commande prête… | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Floy-backpack%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Floy_backpack%2Fafficher_changement.yaml) |
| ↔️ **Clignotants depuis un bouton** | Flèche gauche, droite ou feux de détresse depuis une télécommande, un bouton de guidon ou un `input_button` | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Floy-backpack%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Floy_backpack%2Fclignotants.yaml) |
| 🛵 **Tournée de livraison** | Avec [Ma tournée](https://github.com/Dujonkev/ma-tournee) : mode livraison au départ, nombre de livraisons du jour à chaque arrêt, animation d'origine au retour | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Floy-backpack%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Floy_backpack%2Ftournee_livraison.yaml) |
| 🔁 **Messages en boucle** | Plusieurs messages (« Titre \| texte », un par ligne) qui défilent quand un déclencheur s'allume, si le sac est à portée | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Floy-backpack%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Floy_backpack%2Fmessages_en_boucle.yaml) |

Après l'import : **Paramètres → Automatisations et scènes → Blueprints**, puis crée l'automatisation.

## ⚙️ Réglages

Avec **Configurer** sur l'intégration :

| Réglage | Rôle |
| --- | --- |
| Animation par défaut | Ce que le sac affiche après chaque message : l'animation enregistrée dans le sac, une icône ou ton image |
| Mon image ou mon GIF | Fichier à envoyer, redimensionné en 64×64. L'envoyer suffit à le choisir |
| Durée d'affichage d'une notification | 30 s par défaut; `0` = reste affichée |
| Couleur du texte | Couleur par défaut des messages |
| Couleur du titre | Couleur par défaut des titres (jaune) |

## ⚠️ Limites et dépannage

- **Portée** : le sac n'est joignable qu'à portée d'un adaptateur ou d'un proxy Bluetooth. En déplacement, Home Assistant ne le voit pas.
- **Animation par défaut** : c'est Home Assistant qui l'envoie. Si le sac est rallumé loin de la maison, il montre l'animation enregistrée dans sa mémoire, qui se change avec LOY SPACE.
- **Une seule connexion** : fermez l'appli LOY SPACE. Home Assistant libère la connexion 20 s après le dernier envoi pour que le téléphone puisse reprendre la main.
- **Envoi qui échoue avec un proxy ESPHome** : les paquets font 243 octets; mettez le proxy à jour (connexions actives et MTU élevé).
- **Luminosité** : son réglage n'est pas encore connu dans le protocole.
- **Diagnostics** : **Paramètres → Appareils et services → Sac à dos LED → ⋮ → Télécharger les diagnostics** (connexion, portée, dernier message, dernière annonce Bluetooth; adresse masquée). Joignez-les à une [issue](https://github.com/Dujonkev/loy-backpack/issues).

## 🙏 Remerciements et licence

Protocole Bluetooth décodé par le projet [nyan-led-skills](https://github.com/stared/nyan-led-skills). Cette intégration est une implémentation indépendante, sans lien avec le fabricant.

Code sous licence [MIT](LICENSE). La police DejaVu Sans Condensed Bold (`custom_components/loy_backpack/fonts`) est distribuée sous sa propre licence libre : voir [LICENSE-DejaVu.txt](custom_components/loy_backpack/fonts/LICENSE-DejaVu.txt).
