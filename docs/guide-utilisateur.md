# Guide d'utilisation — EOS TRAKTOR

EOS TRAKTOR transforme un **Traktor Kontrol S8** en pupitre de commande pour console **ETC Eos**. Le pont lit le S8 directement en USB, allume ses LED et dessine sur ses deux écrans. De l'autre côté, il pilote l'Eos en OSC (UDP).

```
S8 (USB) ── HID : boutons, faders, knobs, LED ──┐
         └─ bulk : 2 écrans 480×272 ────────────┤ ordinateur : s8_eos_bridge.py ──UDP OSC──► Eos
                                                 └ interface : http://localhost:8080
```

Sommaire :
1. [Installation](#1-installation)
2. [Libérer le S8 de l'agent Native Instruments](#2-libérer-le-s8-de-lagent-native-instruments)
3. [Régler l'Eos](#3-régler-leos)
4. [L'interface web](#4-linterface-web)
5. [Assigner les contrôles : la façade](#5-assigner-les-contrôles--la-façade)
6. [Les écrans du S8](#6-les-écrans-du-s8)
7. [Les LED](#7-les-led)
8. [Écran d'accueil et veille](#8-écran-daccueil-et-veille)
9. [Modèle par défaut](#9-modèle-par-défaut)
10. [Dépannage](#10-dépannage)

---

## 1. Installation

Il faut **Python 3.11, 3.12 ou 3.13**. Python 3.15 est encore trop récent : certains modules n'existent pas encore en version précompilée pour lui. Il peut cependant rester installé à côté.

| Système | Lancer le pont | Tester sans S8 |
|---|---|---|
| Windows | `Lancer_Windows.bat` | `Simulation_sans_S8_Windows.bat` |
| macOS | `Lancer_Mac.command` | `Simulation_sans_S8_Mac.command` |
| Linux | `python3 s8_eos_bridge.py` | `python3 s8_eos_bridge.py --sim` |

Au premier lancement sous Windows, le lanceur crée un environnement isolé (`.venv`) dans le dossier du pont et y installe les modules de `requirements.txt` (1 à 2 minutes). Ensuite, l'interface s'ouvre dans le navigateur, à l'adresse http://localhost:8080.

Avant de lancer le pont :
- **ne mettez pas le S8 en mode MIDI** : allumez-le normalement, avec son alimentation ;
- **fermez Traktor**.

Options en ligne de commande : `--port 8080`, `--no-browser`, `--config fichier.json`, `--sim`.

## 2. Libérer le S8 de l'agent Native Instruments

Le service matériel NI (`NIHardwareAgent`) s'empare du S8 dès qu'il est branché. Il faut l'arrêter : le bouton **« Arrêter l'agent NI »** de l'interface s'en charge, puis reconnecte le S8.

### Windows
- **Commandes et LED** : le bouton « Arrêter l'agent NI » suffit.
- **Écrans** : l'interface des écrans est tenue par le pilote NI (`niks8usb`). Il faut la passer, **une seule fois**, sur le pilote générique **WinUSB** :
  1. Téléchargez **Zadig** sur https://zadig.akeo.ie.
  2. Menu *Options ▸ List All Devices*.
  3. Choisissez **« Traktor Kontrol S8 BD »**. C'est l'interface 6 (`MI_06`), et à gauche le pilote actuel doit être `niks8usb`. Ne touchez **à aucune autre interface** : l'audio et les commandes doivent garder leurs pilotes.
  4. Pilote cible **WinUSB**, puis *Replace Driver*.
  5. **Redémarrez le PC** (*Redémarrer*, et non *Arrêter*), le S8 branché sur le **même port USB**. Sans ce redémarrage, Windows affiche WinUSB mais garde l'ancien pilote chargé.
  6. Vérifiez avec `Diagnostic_ecrans_Windows.bat` : l'écran gauche doit devenir noir et le droit orange.

  Le pont parle directement à WinUSB (`s8_winusb.py`), sans libusb, qui refuse cette interface composite. `Redemarrer_interface_ecrans_Windows.bat` tente de redémarrer l'interface sans redémarrer le PC, mais cela ne fonctionne pas toujours.

  **Revenir à Traktor** : dans le *Gestionnaire de périphériques*, clic droit sur **Traktor Kontrol S8 BD** ▸ *Désinstaller l'appareil*. Cochez « Tenter de supprimer le pilote », puis débranchez et rebranchez le S8. En dernier recours, réinstallez le pilote du S8 depuis Native Access. Tant que WinUSB est en place, Traktor fonctionne, mais sans les écrans.

### macOS
1. Cliquez sur **« Arrêter l'agent NI »**. Pour revenir à Traktor, cliquez sur **« Rendre le S8 à Traktor »**, ou redémarrez le Mac.
2. Si les commandes ne réagissent pas, allez dans *Réglages Système ▸ Confidentialité et sécurité ▸ Surveillance de l'entrée* et autorisez le Terminal.

> macOS n'a pas encore été testé sur un vrai S8.

### Linux
Copiez `99-traktor-s8.rules` dans `/etc/udev/rules.d/`, puis débranchez et rebranchez le S8.

> Linux n'a pas encore été testé sur un vrai S8.

Une fois le S8 libéré, les voyants **S8 commandes** et **S8 écrans** de l'interface passent au vert.

## 3. Régler l'Eos

Sur la console, allez dans `Setup ▸ System ▸ Show Control ▸ OSC` :

| Réglage | Valeur |
|---|---|
| OSC RX (UDP) | activé, port **8000** |
| OSC TX (UDP) | activé, port **8001** |
| OSC TX IP Address | l'IP de l'ordinateur (affichée dans l'interface) |
| String RX/TX | activé |

Reliez l'ordinateur au port Ethernet de la console, dans le même sous-réseau, et coupez tout VPN (cause classique de « envoi OK, aucun retour »). Le voyant **Eos** passe au vert quand la console répond aux pings OSC.

Le pont travaille avec un **utilisateur OSC virtuel** (5 par défaut), pour ne pas mélanger sa ligne de commande avec celle de l'opérateur. Mettez `-1` pour partager celle de la console.

## 4. L'interface web

![Interface complète](images/interface.png)

**Colonne de gauche** :
- **Console Eos** : IP, ports et utilisateur OSC.
- **Traktor Kontrol S8** : connexion, agent NI, réglages des écrans.
- **Veille** : réglages de l'animation.
- **Ligne de commande** : ce qui est tapé sur l'Eos, et un champ pour envoyer de l'OSC libre.
- **Moniteur** : journal de ce qui se passe.

**Colonne de droite** :
- **Aperçu des deux écrans**, en direct.
- **Façade S8** et **Liste détaillée** : les deux façons d'éditer les assignations.
- **Sonde LED** : pour identifier une LED non répertoriée.

Le titre affiche le numéro de version.

## 5. Assigner les contrôles : la façade

![Façade](images/facade.png)

L'onglet **Façade S8** dessine le contrôleur, contrôle par contrôle : FX, écrans, decks et mixer (162 contrôles physiques).

- **Choisir un contrôle** : cliquez dessus, ou **touchez-le sur le S8** si la sélection automatique est cochée. Son éditeur s'ouvre dessous, avec chaque entrée du contrôle (**Appui**, **Toucher**, **Rotation**, **Position**) et les actions Eos qui y sont associées.
- **Ajouter une action** : **+ Ajouter une action** propose déjà le type adapté (touche pour un bouton, roue pour un encodeur, fader pour un fader ou un touchstrip).
- **SHIFT** : le sélecteur **Couche normale / Couche SHIFT** affiche et édite ce que fait chaque contrôle quand SHIFT est tenu. **⧉** copie une action sur l'autre couche.
- **Affichage en direct** : les appuis apparaissent en bleu, les LED en halo (faible ou fort, à la couleur des pads), et les faders, knobs et crossfader à leur position réelle.

### Actions disponibles

| Action | Envoie | Cible (exemples) |
|---|---|---|
| Touche Eos | `/eos/key/<cible>`, 1 à l'appui et 0 au relâché | `go_0`, `stop`, `enter`, `full`, `at` |
| Fader OSC | `/eos/fader/<banque>/<n>`, de 0 à 1 | `1/3` (visible sur l'Eos dans « OSC Faders ») |
| Fader OSC : bump | `/eos/fader/<banque>/<n>/fire` | `1/3` |
| Submaster | `/eos/sub/<n>`, de 0 à 1 | `1` |
| Roue paramètre | `/eos/wheel/<param>`, en crans ± | `intensity`, `pan`, `fine/tilt` |
| Paramètre absolu | `/eos/param/<param>`, de min à max | `pan` |
| Commande (efface) | `/eos/newcmd` | `Chan 1 Full#` (`#` = Enter) |
| Commande (ajoute) | `/eos/cmd` | `Thru 10#` |
| OSC libre | l'adresse de votre choix | `/eos/macro/fire` |
| Modificateur SHIFT | active la couche Shift tant qu'il est tenu | — |

### Réglages utiles

- **Roue**, sensibilité :
  - pour un knob ou un fader, c'est le nombre de crans pour toute la course (100 par défaut) ;
  - pour un encodeur, c'est le nombre de crans par cran du S8 ;
  - une valeur négative inverse le sens.
- **Knobs sous les écrans** : le pont garde une position virtuelle. Assignés à un fader, un sub ou un paramètre, ils font donc +/− sans saut de valeur.
- **Touchstrips** : leur position peut servir de fader.
- **Sens inversé** sur un fader : min 1, max 0.

L'onglet **Liste détaillée** présente toutes les assignations dans un tableau, avec le bouton **Apprendre**.

Les réglages sont enregistrés dans `s8_eos_config.json`, à côté du pont. **Exporter** et **Importer** servent à sauvegarder ou partager un mapping.

## 6. Les écrans du S8

![Écrans](images/ecrans.png)

- **Écran gauche** :
  - la ligne de commande Eos en grand (en rouge si l'Eos répond « Error ») ;
  - la sélection en cours ;
  - la dernière action ;
  - les noms et valeurs des knobs et faders gauches (K1–K4, F1–F4).
- **Écran droit** :
  - le cue en cours, avec la progression du fondu ;
  - le cue suivant ;
  - les paramètres actifs (Intens, Pan, Tilt…) ;
  - les knobs et faders droits.
- Les noms changent quand on tient SHIFT, et un contrôle qu'on touche s'affiche en bleu.

L'image est rafraîchie environ 12 fois par seconde. Seules les zones modifiées sont envoyées, avec les opérations LITERAL, REPEAT et SKIP du protocole.

## 7. Les LED

66 contrôles ont une LED connue. Pour chaque action, choisissez son comportement :

| Mode | Comportement |
|---|---|
| Faible, fort à l'appui | mode par défaut |
| Toujours allumée | |
| Éteinte | |
| Clignote pendant un fondu | idéal pour GO |
| Allumée quand SHIFT est tenu | |
| Bascule à chaque appui | |

Les pads ont en plus une couleur, à choisir parmi les 17 de la palette.

D'autres LED renseignent sur l'état général :
- **barres des touchstrips** (25 LED) : la valeur assignée au touchstrip, ou à défaut la progression du cue en cours ;
- **LED DECK blanche** : l'Eos répond ;
- **LED DECK bleue** : SHIFT est tenu.

Pour une LED non répertoriée, la **sonde LED** (en bas de l'interface) allume un octet d'un rapport LED. Notez l'adresse qui correspond (ex. `80:33`) et reportez-la dans le champ LED de l'action.

## 8. Écran d'accueil et veille

**Écran d'accueil** : le logo animé (`splash.gif`) se joue sur les deux écrans à la connexion du S8. Le bouton « Rejouer l'accueil » le relance. Pour le changer, remplacez le fichier par un GIF, un PNG ou un JPG.

**Veille** :

![Veille](images/veille.gif)

- **Déclenchement** : après un délai sans activité (3 min par défaut), un personnage traverse les deux écrans comme s'ils formaient une seule bande. L'interface reste visible, assombrie, derrière lui.
- **Arrêts** : lors de 75 % des traversées (réglable), il s'arrête au milieu d'un écran et joue une attitude au hasard.
- **Activité** : toute action sur le S8, ainsi que tout changement côté Eos (ligne de commande, cue lancé), compte comme une activité.
- **Pendant un fondu** : la veille ne démarre pas.
- **Réveil** : le premier contact sur le S8 réveille l'écran **sans rien envoyer à l'Eos**, pour éviter un GO accidentel. Cette option peut être désactivée.
- **Réglages** (bloc « Veille ») : délai, vitesse, taille, fond (interface assombrie ou noir), pourcentage d'arrêts, et **« Tester l'animation »**.

**Changer de personnage** : remplacez les images du dossier `sprites/`.
- **Marche** : des PNG transparents `marche_01.png`, `marche_02.png`…, le personnage marchant vers la droite. Elles sont retournées automatiquement pour la marche vers la gauche.
- **Attitudes d'arrêt** : des PNG `pause_<nom>_01.png`…, déclarées dans `sprites/animations.json` avec leur vitesse (images par seconde) et le temps de pause sur la dernière image.
- **Échelle commune** : toutes les images partagent la même échelle. `ref_height` est la hauteur du canevas de marche.

## 9. Modèle par défaut

| Zone | Contrôle | Action Eos |
|---|---|---|
| Les deux decks | SHIFT | couche Shift |
| Deck gauche | Play / Cue | GO / STOP |
| Deck gauche | Knobs 1–4 (sous l'écran) | roues Intensité / Pan / Tilt / Zoom |
| Deck gauche | Faders 1–4 | faders OSC 1/1 à 1/4 |
| Deck gauche | On 1–4 | bump de ces faders |
| Deck gauche | Browse (rotation / appui) | Intensité / Full |
| Deck gauche | Encodeur Loop | Intensité fine |
| Deck gauche | Pads 1–8 | Chan 1 à 8 (en couleurs) |
| Deck droit | Play / Cue | GO / STOP |
| Deck droit | SHIFT + Cue | BACK |
| Deck droit | Sync / Hotcue | Next / Last |
| Deck droit | Knobs 1–4 | Edge / Iris / Focus / CTO |
| Deck droit | Faders 1–4 | faders OSC 1/5 à 1/8 |
| Deck droit | Browse (appui) | Enter |
| Deck droit | Pads 1–8 | At, Thru, Full, Out, +, −, Clear, Enter |
| Mixer | Line faders A–D | Sub 1–4 |
| Mixer | Crossfader | Sub 5 |

## 10. Dépannage

| Symptôme | Que faire |
|---|---|
| Erreur d'installation des modules (hidapi, numpy) | Installez Python 3.13 : le lanceur le choisira tout seul |
| Voyant « S8 commandes » rouge | Fermez Traktor, puis « Arrêter l'agent NI » |
| Voyant « S8 écrans » rouge (Windows) | Zadig sur « Traktor Kontrol S8 BD », puis **redémarrage du PC** ; vérifiez avec `Diagnostic_ecrans_Windows.bat` |
| Écrans noirs alors que le voyant est vert | Changez *Init écran* (0x14 / 0x50 / 0x64), puis « Réinitialiser les écrans » |
| Rouge et bleu inversés | Cochez « Inverser rouge / bleu » |
| Le S8 réagit mais l'Eos ne reçoit rien | Vérifiez l'IP, le port 8000, OSC RX sur la console, le pare-feu |
| L'Eos reçoit mais le voyant Eos reste rouge | Vérifiez OSC TX IP, le port 8001, le pare-feu (UDP entrant), le VPN |
| Une roue ou un knob tourne à l'envers | Sensibilité négative |
| Une LED reste éteinte | Sonde LED, puis adresse dans le champ LED de l'action |

Le moniteur de l'interface donne le détail de chaque erreur, sur les lignes qui commencent par ⚠.
