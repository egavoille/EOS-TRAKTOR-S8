#!/bin/bash
cd "$(dirname "$0")"
python3 -m pip install -q --user -r requirements.txt 2>/dev/null || python3 -m pip install -q -r requirements.txt
python3 s8_eos_bridge.py --sim
