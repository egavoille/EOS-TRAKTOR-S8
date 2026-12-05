# Crédits et licences

## Code
Le code d'EOS TRAKTOR est distribué sous **licence MIT** (voir `LICENSE`).

## Protocole du Traktor Kontrol S8 — CC BY 4.0
La table des contrôles HID, les adresses LED, la palette des pads, le format des trames d'écran et l'initialisation F8 (`s8_controls.json`) sont dérivés de :

> *kontrol-s8-protocol — Traktor Kontrol S8 Hardware Protocol, Independent Reverse Engineering*, par **gusgustavodj**
> https://github.com/gusgustavodj/kontrol-s8-protocol
> Licence **Creative Commons Attribution 4.0 International (CC BY 4.0)**

La façade de l'interface web (`s8_layout.json` : contrôles physiques, entrées HID associées et LED) est dérivée de l'*Interactive Hardware Protocol Atlas* du même dépôt (CC BY 4.0).

Modifications apportées :
- extraction des données en `s8_controls.json` et `s8_layout.json` ;
- libellés en français ;
- champs analogiques relevés sur un seul octet élargis à deux octets (octet bas déduit) ;
- ajout des boutons Filter et de la position des touchstrips depuis l'Atlas.

Les scripts de génération se trouvent dans `tools/`.

## Polices
DejaVu Sans Condensed et DejaVu Sans Mono, sous licence libre Bitstream Vera / DejaVu (voir `fonts/LICENSE_DejaVu.txt`).

## Logo et personnage
Le logo « EOS TRAKTOR » (`splash.gif`) et les sprites du personnage (`sprites/`) sont la propriété de l'auteur du projet. Ils servent à illustrer EOS TRAKTOR ; pour tout autre usage, demande d'abord l'autorisation.

## Marques
- Traktor, Kontrol S8 et Native Instruments sont des marques de Native Instruments GmbH.
- ETC et Eos sont des marques d'Electronic Theatre Controls, Inc.
- AC/DC est une marque de ses ayants droit.

EOS TRAKTOR est un projet indépendant, non affilié à ces sociétés, et non approuvé par elles.
