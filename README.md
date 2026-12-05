<p align="center">
  <img src="docs/images/banniere.png" alt="EOS TRAKTOR — le Traktor Kontrol S8 devient un pupitre pour console ETC Eos" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licence MIT" src="https://img.shields.io/badge/licence-MIT-f2a33a"></a>
  <img alt="Python 3.11 à 3.13" src="https://img.shields.io/badge/python-3.11%20%E2%80%93%203.13-3776ab">
  <img alt="Windows validé" src="https://img.shields.io/badge/Windows-valid%C3%A9-3ec46d">
  <img alt="macOS et Linux expérimentaux" src="https://img.shields.io/badge/macOS%20%C2%B7%20Linux-exp%C3%A9rimental-8b929c">
  <img alt="Version 2.4" src="https://img.shields.io/badge/version-2.4-121417">
</p>

# EOS TRAKTOR

**Un Traktor Kontrol S8 transformé en pupitre de commande pour console ETC Eos.**

Le contrôleur DJ de Native Instruments sert ici de surface de contrôle lumière. Ses faders, knobs, pads et touches envoient des commandes OSC à l'Eos. Ses deux écrans couleur affichent la ligne de commande, les cues et les paramètres, et ses LED suivent ce qui se passe. Tout se règle depuis une page web qui représente le S8 contrôle par contrôle.

EOS TRAKTOR fonctionne **sans Traktor et sans mode MIDI** : il parle directement au matériel en USB.

<p align="center">
  <img src="docs/images/ecrans.png" alt="Les deux écrans du S8 : ligne de commande Eos à gauche, cues et paramètres à droite" width="90%">
</p>

## Fonctionnalités

- **Contrôle direct du S8** : 185 entrées (touches, pads, faders, knobs, encodeurs, touchers, position des touchstrips), lues directement en HID.
- **Commandes Eos en OSC** :
  - touches (GO, STOP, Full, At, Thru…) ;
  - faders et bumps OSC ;
  - submasters ;
  - roues de paramètres ;
  - paramètres absolus ;
  - lignes de commande complètes ;
  - OSC libre.
- **Couche SHIFT** : chaque contrôle peut avoir une seconde fonction.
- **Deux écrans 480×272** :
  - ligne de commande ;
  - sélection ;
  - cue en cours avec progression du fondu ;
  - cue suivant ;
  - paramètres actifs ;
  - noms et valeurs des knobs et faders situés sous chaque écran.
- **LED** sur 66 contrôles, avec 6 comportements :
  - faible, fort à l'appui ;
  - toujours allumée ;
  - éteinte ;
  - clignote pendant un fondu ;
  - allumée avec SHIFT ;
  - bascule.

  Les pads ont en plus une couleur, et les barres des touchstrips affichent une valeur ou la progression du cue.
- **Façade interactive** : le S8 est dessiné dans le navigateur. On clique sur un contrôle, ou on le touche sur le S8, pour lui associer des commandes et régler sa LED. Les appuis, les LED, les positions et les écrans s'y affichent en direct.
- **Retours de l'Eos** : ligne de commande de l'utilisateur OSC, cues, sélection, paramètres, noms des faders et ping de connexion.
- **Écran d'accueil animé** et **veille** : un personnage traverse les écrans quand la console est au repos. Le premier contact réveille l'écran sans rien envoyer à l'Eos.
- **Mode simulation**, pour découvrir et préparer un mapping sans le S8.

<p align="center">
  <img src="docs/images/facade.png" alt="La façade interactive : le S8 dessiné, avec l'éditeur des actions et des LED" width="100%">
</p>

## Démarrage rapide

1. **Téléchargez** le dépôt (*Code ▸ Download ZIP*), ou clonez-le, puis décompressez-le dans un dossier.
2. **Installez Python 3.13** (3.11 et 3.12 conviennent aussi) depuis https://www.python.org.
3. **Fermez Traktor**, puis allumez le S8 normalement, **sans le mode MIDI**.
4. **Lancez** `Lancer_Windows.bat` (Windows) ou `Lancer_Mac.command` (macOS). Les modules s'installent au premier lancement, puis l'interface s'ouvre sur http://localhost:8080.
5. Dans l'interface, cliquez **« Arrêter l'agent NI »** pour que le pont prenne la main sur le S8.
6. **Sur l'Eos**, allez dans `Setup ▸ System ▸ Show Control ▸ OSC` et réglez :
   - OSC UDP RX, port **8000** ;
   - OSC UDP TX, port **8001** ;
   - OSC TX IP = l'IP de l'ordinateur (affichée dans l'interface).

   Cliquez ensuite **« Connecter Eos »**.
7. **Écrans sous Windows** (une seule fois) :
   1. Avec [Zadig](https://zadig.akeo.ie), passez l'interface **« Traktor Kontrol S8 BD »** sur **WinUSB**.
   2. **Redémarrez le PC.**
   3. Vérifiez avec `Diagnostic_ecrans_Windows.bat`.

Pour essayer sans le S8, lancez `Simulation_sans_S8_Windows.bat`, `Simulation_sans_S8_Mac.command` ou `python3 s8_eos_bridge.py --sim`.

📖 Le **[guide d'utilisation](docs/guide-utilisateur.md)** détaille l'installation sur chaque système, le réglage de l'Eos, la façade, les actions, les LED, la veille et le dépannage.

## La veille

<p align="center">
  <img src="docs/images/veille.gif" alt="Animation de veille : un personnage traverse les deux écrans et s'arrête boire une bière" width="90%">
</p>

Les sprites sont de simples PNG transparents, dans `sprites/`. Vous pouvez les remplacer par votre propre personnage : voir le [guide](docs/guide-utilisateur.md#8-écran-daccueil-et-veille).

## Comment ça marche

```
 Traktor Kontrol S8                    EOS TRAKTOR (Python)                    ETC Eos
┌──────────────────┐  HID (IF5)      ┌──────────────────────┐  OSC UDP 8000  ┌─────────┐
│ touches, faders, │ ──────────────► │ décodage → actions   │ ─────────────► │         │
│ knobs, pads      │ ◄────────────── │ LED                  │                │ console │
│ 2 écrans 480×272 │ ◄────────────── │ rendu des écrans     │ ◄───────────── │         │
└──────────────────┘  bulk (IF6)     └──────────┬───────────┘  OSC UDP 8001  └─────────┘
                                                │ http://localhost:8080
                                                ▼
                                    interface web (façade, réglages)
```

| Fichier | Rôle |
|---|---|
| `s8_eos_bridge.py` | Le pont : lecture du S8, actions OSC, retours Eos, LED, écrans, veille, serveur web |
| `s8_hw.py` | Couche matériel : décodage HID, rapports LED, encodeur de trames d'écran (RGB565, différentiel) |
| `s8_winusb.py` | Accès direct à WinUSB pour les écrans sous Windows (sans libusb) |
| `s8_screens.py` | Rendu des écrans, de l'écran d'accueil et de la veille (Pillow) |
| `interface.html` | Interface web : façade, éditeur, liste, réglages, moniteur |
| `s8_controls.json`, `s8_layout.json` | Tables du protocole : entrées HID, LED, contrôles physiques |
| `diag_ecrans.py` | Diagnostic des pilotes et des écrans |
| `tools/` | Scripts de génération des tables du protocole |
| `tests/` | Tests du format de trame et du décodage HID |

Les écrans reçoivent des trames RGB565 big-endian. Seules les zones modifiées sont transmises, ce qui permet de suivre les faders et d'animer la veille sans saturer l'USB.

## État du projet

| | État |
|---|---|
| Commandes HID et OSC vers l'Eos | ✅ validé sur un vrai S8 (Windows 10) |
| Écrans (WinUSB direct) | ✅ validé (Windows 10) |
| Écran d'accueil animé | ✅ validé sur un vrai S8 |
| Façade interactive, veille animée | 🔶 testées en simulation, à confirmer sur le S8 |
| Position des touchstrips, LED ajoutées en v2.2 | 🔶 issues du protocole, à confirmer à l'usage |
| macOS / Linux | 🔶 prévus, pas encore testés sur matériel |

Les retours (issues) sont bienvenus, en particulier sur macOS et Linux.

## Crédits

- **Protocole du S8** : [kontrol-s8-protocol](https://github.com/gusgustavodj/kontrol-s8-protocol) de **gusgustavodj**, une rétro-ingénierie indépendante (CC BY 4.0). Sans ce travail, l'accès aux écrans et aux LED n'aurait pas été possible.
- **Polices** DejaVu.
- **OSC** : [python-osc](https://github.com/attwad/python-osc). **USB** : [hidapi](https://github.com/trezor/cython-hidapi), [pyusb](https://github.com/pyusb/pyusb). **Images** : [Pillow](https://python-pillow.org), [NumPy](https://numpy.org).

Le détail des crédits et des licences est dans [NOTICE.md](NOTICE.md).

> Projet indépendant, non affilié à Native Instruments ni à ETC, et non approuvé par eux. Traktor et Kontrol S8 sont des marques de Native Instruments GmbH ; ETC et Eos sont des marques d'Electronic Theatre Controls, Inc.

## Licence

Code sous licence [MIT](LICENSE). Les tables du protocole sont sous CC BY 4.0. Le logo et le personnage appartiennent à l'auteur : voir [NOTICE.md](NOTICE.md).

---

### In English

**EOS TRAKTOR** turns a Native Instruments **Traktor Kontrol S8** into a control surface for **ETC Eos** lighting consoles.

It talks to the S8 directly over USB, with no Traktor and no MIDI mode:
- it reads every control over HID;
- it drives the LEDs;
- it draws on both 480×272 color displays: Eos command line, cues, active parameters, knob and fader labels.

It sends Eos commands over OSC (UDP). A browser page shows a drawing of the S8: click a control, or touch it on the hardware, to map it to Eos keys, faders, subs, parameter wheels or command lines, and to set its LED behavior.

The project is written in Python. It is validated on Windows 10; macOS and Linux are experimental. The user interface and documentation are in French. The S8 protocol data comes from [kontrol-s8-protocol](https://github.com/gusgustavodj/kontrol-s8-protocol) (CC BY 4.0).
