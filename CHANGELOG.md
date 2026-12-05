# Historique des versions

## 2.4 — 2 décembre 2026
- **Veille** : le personnage s'arrête au hasard au milieu d'un écran, joue une attitude (soulever la casquette, la bière), puis repart.
- Réglage du pourcentage de traversées avec arrêt.
- Attitudes déclarées dans `sprites/animations.json` (vitesse, pause sur la dernière image), à la même échelle que la marche.

## 2.3 — 2 décembre 2026
- **Veille animée** : après un délai sans activité, un personnage traverse les deux écrans comme une seule bande, sur l'interface assombrie.
- Le premier contact sur le S8 réveille l'écran sans rien envoyer à l'Eos (option).
- Pas de veille pendant un fondu ; activité détectée sur le S8 et côté Eos.
- Réglages : délai, vitesse, taille, fond, bouton « Tester l'animation ».

## 2.2 — 1er décembre 2026
- **Façade interactive** : le S8 dessiné dans l'interface (162 contrôles physiques). Clic, ou contact sur le S8, pour éditer les actions de chaque entrée (Appui, Toucher, Rotation, Position).
- Couches normale et SHIFT ; appuis, LED, faders et écrans affichés en direct.
- **LED** : 66 contrôles grâce à l'Atlas du protocole, 6 modes par action, couleur des pads.
- Nouveaux contrôles : boutons Filter du mixer, **position des touchstrips** (utilisable comme fader).
- Barres de LED des touchstrips : valeur assignée ou progression du cue.

## 2.1 — 1er décembre 2026
- **Écran d'accueil animé** (`splash.gif`) sur les deux écrans à la connexion, avec le bouton « Rejouer l'accueil ».
- Numéro de version affiché dans l'interface ; messages d'accueil dans le moniteur.

## 2.0 — 1er décembre 2026
- **Accès direct au S8**, sans Traktor ni mode MIDI : contrôles et LED en HID, deux écrans en USB bulk.
- Rendu des écrans : ligne de commande, sélection, cues et progression, paramètres actifs, knobs et faders.
- Windows : écrans via **WinUSB direct** (`s8_winusb.py`), libusb ne pouvant pas prendre l'interface composite.
- Lanceurs Windows avec environnement `.venv` et choix automatique de Python 3.13, 3.12 ou 3.11.
- Outils de diagnostic et de redémarrage de l'interface des écrans.

## 1.0 — 1er décembre 2026
- Première version : S8 en **mode MIDI** (SHIFT + BACK), traduit en OSC pour l'Eos, avec mode « apprendre ».
- Sans écrans : en mode MIDI, le S8 est piloté par l'agent NI.
