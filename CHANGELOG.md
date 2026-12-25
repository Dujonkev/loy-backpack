# Journal des versions

## 1.7.2

- **Reconfigurer** : l'intégration se recharge avec la méthode demandée par les versions récentes de Home Assistant (plus d'avertissement dans les journaux).

## 1.7.1

- **Correction** : l'animation par défaut est aussi envoyée quand le sac est allumé après un redémarrage de Home Assistant.

## 1.7.0

- **Animation par défaut** : choisis dans **Configurer** ce que le sac affiche après chaque message : ton image, ton GIF ou une icône intégrée. L'image s'envoie directement depuis le téléphone ou l'ordinateur et elle est redimensionnée en 64×64.
- L'animation choisie revient aussi quand le sac est rallumé ou de nouveau à portée de Home Assistant.
- **Correction** : si le sac s'éloigne pendant un message, le message est retiré à son retour. Avant, il restait affiché.
- Sans réglage, rien ne change : le sac reprend l'animation enregistrée dans sa mémoire.

## 1.6.1

- **Correction** : la carte se met à jour toute seule après une nouvelle version. Avant, le navigateur pouvait garder l'ancienne pendant des heures.

## 1.6.0

- **Correction** : le sac répétait la dernière commande et l'intégration y voyait un refus (« Le sac a refusé les données : 0x36 »). L'envoi n'est plus signalé en erreur.
- **Compte à rebours** : nouvelle action `loy_backpack.compte_a_rebours` (« J-3 » et le nom de l'événement).
- **Icônes de fêtes** : sapin, cadeau, flocon et étoile.
- **Carte refaite**, en français et en anglais : aperçu de l'écran, message en couleur, clignotants, douze icônes et compte à rebours de Noël.

## 1.5.0

- **Carte Lovelace intégrée** pour piloter le sac depuis le tableau de bord.
- **Image « Aperçu de l'écran »** : ce qui est affiché sur le sac, visible dans Home Assistant.
- **Nouvelles actions** : afficher une **image, un GIF animé ou une capture de caméra** (redimensionnés en 64×64) et afficher une **icône pixel-art** intégrée, avec couleur et durée au choix.
- **Nouveaux capteurs** : force du signal, vu pour la dernière fois, durée du dernier transfert.
- **Ajout manuel par adresse MAC** quand le sac n'est pas détecté en Bluetooth.
- Connexion Bluetooth plus fiable (verrous, nouvelles tentatives, déconnexion propre en cas d'échec) ; détection du sac par son identifiant Bluetooth.
- Icônes pour toutes les entités, diagnostics complétés, textes français et anglais complets.

## 1.4.0

- **Reconfigurer** : remplace le sac par un autre sans perdre les entités ni les automatisations.

- Documentation : installation via le **Marketplace** de Home Assistant (au lieu de HACS).
- README réorganisé : démarrage rapide, fonctionnalités, entités, tableau des actions,
  exemples, réglages et dépannage.
- Image d'aperçu des fonctionnalités et vignette de partage (`docs/`).

## 1.3.0

- **Mode livraison** : un sushi avec « Livraison », puis l'heure.
- **Météo en pictogramme**.
- Carte de tableau de bord : boutons mode livraison et clignotants.

## 1.2.0

- **Clignotants** gauche / droite et **feux de détresse**.
- **Messages en rotation** (plusieurs messages en boucle).

## 1.1.2

- Le dernier message affiché est restauré après un redémarrage de Home Assistant.
- Carte de tableau de bord prête à l'emploi et blueprint « Afficher un changement d'état ».

## 1.1.1

- Erreurs traduites (Bluetooth injoignable, contenu trop long, chemin d'image interdit).
- Tests du flux de configuration, des options et des erreurs.

## 1.1.0

- Entité texte **« Message »** : le texte tapé s'affiche sur le sac (vide = animation d'origine).
- Diagnostics téléchargeables (adresse Bluetooth masquée).
- Découverte automatique des sacs YS62….
- Première version publique : notifications Home Assistant sur l'écran 64×64 du sac LOY SPACE.
