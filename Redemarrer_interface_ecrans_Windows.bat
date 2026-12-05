@echo off
rem Lance Redemarrer_interface_ecrans.ps1 en administrateur
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"%~dp0Redemarrer_interface_ecrans.ps1\"'"
