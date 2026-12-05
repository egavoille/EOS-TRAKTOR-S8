# Outils de génération

Ces scripts régénèrent les tables du protocole à partir du dépôt
[kontrol-s8-protocol](https://github.com/gusgustavodj/kontrol-s8-protocol) (CC BY 4.0).
Le pont n'en a pas besoin pour fonctionner : les fichiers générés sont déjà dans le dépôt.

```bash
git clone https://github.com/gusgustavodj/kontrol-s8-protocol /tmp/kontrol-s8-protocol

# 1. Entrées HID, LED de base, palette des pads, initialisation des écrans
python tools/gen_controls.py /tmp/kontrol-s8-protocol s8_controls.json

# 2. Façade : contrôles physiques → entrées HID + LED (à partir de l'Atlas)
python tools/gen_layout.py /tmp/kontrol-s8-protocol s8_layout.json s8_controls.json
```

`slice_sprites.py` contient les fonctions qui ont servi à découper les planches de sprites
(planche PNG transparente → une image par étape, alignée sur les pieds).
