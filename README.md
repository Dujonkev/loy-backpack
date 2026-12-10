<p align="center"><img src="logo.png" width="800" alt="Sac à dos LED pour Home Assistant"></p>

# Sac à dos LED (LOY SPACE) pour Home Assistant

Affiche tes notifications Home Assistant sur l'écran 64×64 des sacs à dos LED pilotés par l'appli **LOY SPACE**
(Nyan Gear, LOY Bags, Gelrova, KWQ, Welaso, HypeBrother… tous fabriqués par Shenzhen Yanse Technology).

Tout passe en Bluetooth local : par l'adaptateur de Home Assistant ou par un proxy Bluetooth ESPHome.

## Ce que tu obtiens

| Entité | Rôle |
|---|---|
| `notify.…_ecran` | Chaque notification envoyée s'affiche sur le sac |
| `button.…_remettre_l_animation` | Efface le message et remet l'animation d'origine |
| `binary_sensor.…_a_portee` | Allumé quand un adaptateur ou un proxy voit le sac |
| `text.…_message` | Tape un message dans le tableau de bord : il s'affiche sur le sac (vide = animation d'origine) |

Actions supplémentaires : `loy_backpack.afficher_texte`, `loy_backpack.afficher_image`
(PNG, JPG ou GIF animé), `loy_backpack.afficher_couleur`, `loy_backpack.effacer`.

- Texte court : affiché en grand et centré.
- Texte long : découpé en pages qui s'enchaînent toutes les 2,5 s (ou texte défilant avec `defilement: true`).
- Un titre optionnel s'affiche en jaune en haut de l'écran.
- Les accents français sont pris en charge.
- Après la durée choisie (30 s par défaut, réglable dans les options), le sac reprend son animation d'origine.
  Mets `0` pour que le message reste affiché.

## Installation

**HACS** : *HACS → ⋮ → Dépôts personnalisés* → ajoute `https://github.com/Dujonkev/loy-backpack`
(catégorie *Intégration*), installe, puis redémarre Home Assistant.

**Manuelle** : copie `custom_components/loy_backpack` dans `/config/custom_components/`, puis redémarre.

Ensuite :

1. Allume le sac (batterie branchée) et **ferme l'appli LOY SPACE** : le sac n'accepte qu'une connexion à la fois.
2. Le sac est normalement découvert tout seul. Sinon, va dans *Paramètres → Appareils et services → Ajouter une intégration → Sac à dos LED*.
   Son nom Bluetooth commence par « YS ».

## Exemples

```yaml
# Notification simple
action: notify.send_message
target:
  entity_id: notify.sac_led_ys5257111003_ecran
data:
  title: Cosmo Sushi
  message: Commande prête !
```

```yaml
# Texte rouge, défilant, qui reste 2 minutes
action: loy_backpack.afficher_texte
target:
  entity_id: notify.sac_led_ys5257111003_ecran
data:
  texte: Scooter à 12 %, pense à le recharger
  titre: Steed-e
  couleur: [255, 0, 0]
  duree: 120
  defilement: true
```

```yaml
# Image ou GIF animé (dossier autorisé, par exemple /config/www)
action: loy_backpack.afficher_image
target:
  entity_id: notify.sac_led_ys5257111003_ecran
data:
  chemin: /config/www/sac/logo.gif
  duree: 0
```

```yaml
# Clignotant à gauche pendant 20 s (droite / detresse aussi possibles)
action: loy_backpack.clignotant
target:
  entity_id: notify.sac_led_ys5257111003_ecran
data:
  direction: gauche
```

Trois boutons sont aussi créés : **Clignotant gauche**, **Clignotant droite** et
**Feux de détresse** (20 s, puis retour à l'animation). Pratique depuis une montre
ou un bouton Zigbee au guidon.

```yaml
# Plusieurs messages en boucle, envoyés en une seule fois
action: loy_backpack.afficher_rotation
target:
  entity_id: notify.sac_led_ys5257111003_ecran
data:
  messages:
    - "Bus 7 | dans 4 min"
    - "{{ now().strftime('%H:%M') }}"
    - "Cosmo Sushi | Commande prête"
  duree_page: 4
```

```yaml
# Météo de Cannes avec pictogramme (soleil, pluie, orage, neige…)
action: loy_backpack.afficher_meteo
target:
  entity_id: notify.sac_led_ys5257111003_ecran
data:
  entite: weather.cannes
  texte: Cannes
  duree: 30
```

L'interrupteur **Mode livraison** affiche un sushi avec « Livraison », puis l'heure
(mise à jour chaque minute), jusqu'à ce que tu le coupes.

Automatisation : n'envoyer que quand le sac est à portée.

```yaml
condition:
  - condition: state
    entity_id: binary_sensor.sac_led_ys5257111003_a_portee
    state: "on"
```

### Diagnostics

**Paramètres → Appareils et services → Sac à dos LED → ⋮ → Télécharger les diagnostics** :
état de la connexion, portée, dernier message et dernière annonce Bluetooth (adresse masquée).

## 🎨 Carte prête à l'emploi

Uniquement des cartes natives de Home Assistant : rien à installer. Tableau de bord →
✏️ **Modifier** → **+ Ajouter une carte** → **Manuel**, puis colle le YAML ci-dessous
(aussi dans [`examples/carte-dashboard.yaml`](examples/carte-dashboard.yaml)).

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

## 🤖 Blueprint : Afficher un changement d'état

[![Importer le blueprint dans Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Floy-backpack%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Floy_backpack%2Fafficher_changement.yaml)

Affiche un message (modèle Jinja, couleur, durée) sur le sac quand une entité change : colis livré, porte ouverte, commande prête… Clique sur le bouton, puis **Paramètres → Automatisations
et scènes → Blueprints → Afficher un changement d'état** pour créer l'automatisation.
Fichier : [`blueprints/automation/loy_backpack/afficher_changement.yaml`](blueprints/automation/loy_backpack/afficher_changement.yaml).

## Limites connues

- Le sac n'est joignable qu'à portée d'un adaptateur ou d'un proxy Bluetooth : en déplacement, Home Assistant ne le voit pas.
- La connexion est libérée 20 s après le dernier envoi, pour que l'appli du téléphone puisse reprendre la main.
- Les paquets font 243 octets. Avec un proxy ESPHome, si l'envoi échoue, vérifie que le proxy est à jour
  (connexions actives et MTU élevé).
- Le réglage de la luminosité n'est pas encore connu dans le protocole.

## Remerciements

Protocole Bluetooth décodé par le projet [nyan-led-skills](https://github.com/stared/nyan-led-skills).
Cette intégration est une implémentation indépendante, sans lien avec le fabricant.

## Licence

Code sous licence MIT (voir [LICENSE](LICENSE)).
La police DejaVu Sans Condensed Bold (`custom_components/loy_backpack/fonts`) est distribuée sous sa propre licence libre : voir [LICENSE-DejaVu.txt](custom_components/loy_backpack/fonts/LICENSE-DejaVu.txt).
