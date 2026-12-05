# -*- coding: utf-8 -*-
"""Diagnostic des écrans du S8 (Interface 6) sous Windows / Mac / Linux."""
import os, sys, subprocess, platform, traceback
try:
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass
os.environ.setdefault("LIBUSB_DEBUG", "3")      # journal détaillé de libusb (stderr)

print("=== Système ===")
print(platform.platform(), "| Python", sys.version.split()[0])

VID, PID = 0x17CC, 0x1370

if sys.platform.startswith("win"):
    print("\n=== Pilotes Windows du S8 (pnputil) ===")
    try:
        out = subprocess.run(["pnputil", "/enum-devices", "/connected", "/drivers"],
                             capture_output=True, text=True, errors="replace", timeout=60).stdout
        blocks = out.split("\n\n")
        hits = [b for b in blocks if "VID_17CC" in b.upper()]
        print("\n\n".join(hits) if hits else "Aucun périphérique VID_17CC trouvé par pnputil")
    except Exception as e:
        print("pnputil indisponible :", e)

print("\n=== libusb ===")
try:
    import usb.core, usb.util, libusb_package
    be = libusb_package.get_libusb1_backend()
    print("backend :", be, "| libusb :", getattr(libusb_package, "__version__", "?"))
    dev = usb.core.find(idVendor=VID, idProduct=PID, backend=be)
    if dev is None:
        print("S8 introuvable via libusb")
        sys.exit(0)
    print(f"S8 trouvé : bus {dev.bus} adresse {dev.address}")
    try:
        cfg = dev.get_active_configuration()
        print("configuration active :", cfg.bConfigurationValue)
        for intf in cfg:
            eps = ", ".join(f"0x{e.bEndpointAddress:02X}" for e in intf)
            print(f"  IF{intf.bInterfaceNumber} alt{intf.bAlternateSetting} classe 0x{intf.bInterfaceClass:02X}/"
                  f"0x{intf.bInterfaceSubClass:02X}  EP: {eps}")
    except Exception as e:
        print("lecture configuration :", repr(e))

    print("\n--- Essai : prendre l'interface 6 ---")
    try:
        usb.util.claim_interface(dev, 6)
        print("OK : interface 6 réservée")
        try:
            # trame noire (vecteur BLACK_1 du protocole) sur l'écran gauche
            frame = bytes.fromhex("84 00 00 60 00 00 00 00 00 00 00 00 01 E0 01 10 "
                                  "01 00 FF 00 00 00 00 00 03 00 00 00 40 00 00 00")
            n = dev.write(0x04, frame, timeout=2000)
            print(f"OK : trame envoyée sur EP 0x04 ({n} octets) → l'écran gauche doit être noir")
        except Exception as e:
            print("écriture EP 0x04 :", repr(e))
        usb.util.release_interface(dev, 6)
    except Exception as e:
        print("ÉCHEC :", repr(e))
    usb.util.dispose_resources(dev)
except Exception:
    traceback.print_exc()
if sys.platform.startswith("win"):
    print("\n=== État réel de MI_06 (PowerShell) ===")
    ps = ("$d = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like '*VID_17CC&PID_1370&MI_06*' }; "
          "$d | Format-List FriendlyName,InstanceId,Status,Problem,Class; "
          "foreach($x in $d){ Get-PnpDeviceProperty -InstanceId $x.InstanceId -KeyName "
          "DEVPKEY_Device_Service,DEVPKEY_Device_DriverInfPath,DEVPKEY_Device_ProblemCode,DEVPKEY_Device_DevNodeStatus "
          "| Format-Table KeyName,Data -AutoSize | Out-String -Width 200 }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           errors="replace", timeout=60)
        print(r.stdout.strip() or r.stderr.strip())
    except Exception as e:
        print("PowerShell :", e)

    print("\n=== WinUSB direct (sans libusb) ===")
    try:
        import winreg, ctypes
        import s8_winusb as w
        guids = w._interface_guids()
        print("GUID d'interface (registre) :", guids)
        print("instances MI_06 :", w._instance_ids())
        for g in guids:
            key = r"SYSTEM\CurrentControlSet\Control\DeviceClasses\\" + g
            try:
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key.replace("\\\\", "\\"))
                subs = []
                i = 0
                while True:
                    try:
                        subs.append(winreg.EnumKey(k, i)); i += 1
                    except OSError:
                        break
                print(f"DeviceClasses {g} :", subs or "(vide)")
            except OSError as e:
                print(f"DeviceClasses {g} : absent ({e})")
        print("chemins SetupDi :", w.find_paths())
        print("points d'accès enregistrés pour MI_06 (toutes classes) :", w.registry_paths() or "AUCUN")
        for pth in w.guessed_paths():
            print("essai chemin construit :", pth)
            try:
                pipe = w.WinUsbPipe(pth)
                print("  → ouvert !")
                pipe.close()
            except OSError as e:
                print("  →", e)
        try:   # initialisation documentée : rapports LED puis feature F8
            import hid
            dh = hid.device(); dh.open(0x17CC, 0x1370)
            for r_, n in ((0x80, 119), (0x81, 119), (0x82, 74)):
                dh.write([r_] + [0] * (n - 1))
            dh.send_feature_report([0xF8, 0xE0, 0x01, 0x10, 0x01, 0x05, 0x60, 0x00, 0x64, 0x32, 0x00])
            dh.close(); print("init F8 envoyée")
        except Exception as e:
            print("init F8 :", repr(e))
        pipe, msg = w.open_s8_display()
        print(msg)
        if pipe:
            frame = bytes.fromhex("84 00 00 60 00 00 00 00 00 00 00 00 01 E0 01 10 "
                                  "01 00 FF 00 00 00 00 00 03 00 00 00 40 00 00 00")
            print("trame noire écran gauche :", pipe.write(frame), "octets")
            frame = bytes.fromhex("84 00 01 60 00 00 00 00 00 00 00 00 01 E0 01 10 "
                                  "01 00 FF 00 FD 27 FD 27 03 00 00 00 40 00 01 00")
            print("trame orange écran droit :", pipe.write(frame), "octets")
            pipe.close()
            print("→ regarde les écrans : gauche noir, droit orange")
    except Exception:
        traceback.print_exc()

print("\n=== fin ===")
