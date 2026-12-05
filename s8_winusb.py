# -*- coding: utf-8 -*-
"""
Accès direct WinUSB (Windows) à l'interface écrans du S8 (MI_06, EP 0x04), sans libusb.
Prérequis : pilote WinUSB installé sur « Traktor Kontrol S8 BD » (Zadig).
"""
import sys
import uuid
import ctypes
from ctypes import wintypes as wt

IS_WIN = sys.platform.startswith("win")

DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
GENERIC_RW = 0x80000000 | 0x40000000
FILE_SHARE_RW = 0x01 | 0x02
OPEN_EXISTING = 3
FILE_FLAGS = 0x80 | 0x40000000          # NORMAL | OVERLAPPED (requis par WinUSB)
INVALID_HANDLE = ctypes.c_void_p(-1).value
PIPE_TRANSFER_TIMEOUT = 0x03

GUID = ctypes.c_ubyte * 16


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", wt.DWORD), ("Reserved", ctypes.c_size_t)]


if IS_WIN:
    _setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
    _winusb = ctypes.WinDLL("winusb", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
    _setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    _setupapi.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID),
                                                      wt.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
    _setupapi.SetupDiEnumDeviceInterfaces.restype = wt.BOOL
    _setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
                                                          ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
                                                          ctypes.c_void_p]
    _setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wt.BOOL
    _setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]

    _k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
    _k32.CreateFileW.restype = ctypes.c_void_p
    _k32.CloseHandle.argtypes = [ctypes.c_void_p]

    _winusb.WinUsb_Initialize.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    _winusb.WinUsb_Initialize.restype = wt.BOOL
    _winusb.WinUsb_Free.argtypes = [ctypes.c_void_p]
    _winusb.WinUsb_SetPipePolicy.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, wt.ULONG, wt.ULONG, ctypes.c_void_p]
    _winusb.WinUsb_SetPipePolicy.restype = wt.BOOL
    _winusb.WinUsb_WritePipe.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, ctypes.c_void_p, wt.ULONG,
                                         ctypes.POINTER(wt.ULONG), ctypes.c_void_p]
    _winusb.WinUsb_WritePipe.restype = wt.BOOL


def _interface_guids(vid=0x17CC, pid=0x1370, mi=6):
    """GUID d'interface publiés par le pilote WinUSB (inscrits par Zadig dans le registre)."""
    import winreg
    guids = []
    base = rf"SYSTEM\CurrentControlSet\Enum\USB\VID_{vid:04X}&PID_{pid:04X}&MI_{mi:02d}"
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
    except OSError:
        return guids
    i = 0
    while True:
        try:
            inst = winreg.EnumKey(k, i)
        except OSError:
            break
        i += 1
        try:
            dp = winreg.OpenKey(k, inst + r"\Device Parameters")
        except OSError:
            continue
        for name in ("DeviceInterfaceGUIDs", "DeviceInterfaceGUID"):
            try:
                val, _ = winreg.QueryValueEx(dp, name)
                for g in (val if isinstance(val, list) else [val]):
                    if g and g not in guids:
                        guids.append(g)
            except OSError:
                pass
    return guids


def _paths_for_guid(gstr):
    g = GUID.from_buffer_copy(uuid.UUID(gstr).bytes_le)
    h = _setupapi.SetupDiGetClassDevsW(ctypes.byref(g), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if not h or h == INVALID_HANDLE:
        return []
    paths = []
    try:
        idx = 0
        while True:
            ifd = SP_DEVICE_INTERFACE_DATA()
            ifd.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not _setupapi.SetupDiEnumDeviceInterfaces(h, None, ctypes.byref(g), idx, ctypes.byref(ifd)):
                break
            idx += 1
            need = wt.DWORD(0)
            _setupapi.SetupDiGetDeviceInterfaceDetailW(h, ctypes.byref(ifd), None, 0, ctypes.byref(need), None)
            if not need.value:
                continue
            buf = ctypes.create_string_buffer(need.value)
            # cbSize de SP_DEVICE_INTERFACE_DETAIL_DATA_W : 8 en 64 bits, 6 en 32 bits
            ctypes.c_uint32.from_buffer(buf).value = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if _setupapi.SetupDiGetDeviceInterfaceDetailW(h, ctypes.byref(ifd), buf, need, None, None):
                paths.append(ctypes.wstring_at(ctypes.addressof(buf) + 4))
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(h)
    return paths


def _instance_ids(vid=0x17CC, pid=0x1370, mi=6):
    import winreg
    base = rf"SYSTEM\CurrentControlSet\Enum\USB\VID_{vid:04X}&PID_{pid:04X}&MI_{mi:02d}"
    out = []
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
        i = 0
        while True:
            try:
                out.append(winreg.EnumKey(k, i))
            except OSError:
                break
            i += 1
    except OSError:
        pass
    return out


def guessed_paths(vid=0x17CC, pid=0x1370, mi=6):
    """Chemins construits à la main : //?/usb#vid_xxxx&pid_xxxx&mi_06#<instance>#{guid} (avec des antislashs)."""
    out = []
    for inst in _instance_ids(vid, pid, mi):
        for g in _interface_guids(vid, pid, mi):
            out.append(rf"\\?\usb#vid_{vid:04x}&pid_{pid:04x}&mi_{mi:02d}#{inst.lower()}#{g.lower()}")
    return out


def registry_paths(vid=0x17CC, pid=0x1370, mi=6):
    """Points d'accès réellement enregistrés pour MI_06, toutes classes confondues."""
    import winreg
    tag = f"vid_{vid:04x}&pid_{pid:04x}&mi_{mi:02d}"
    out = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\DeviceClasses")
    except OSError:
        return out
    i = 0
    while True:
        try:
            cls = winreg.EnumKey(root, i)
        except OSError:
            break
        i += 1
        try:
            ck = winreg.OpenKey(root, cls)
        except OSError:
            continue
        j = 0
        while True:
            try:
                name = winreg.EnumKey(ck, j)
            except OSError:
                break
            j += 1
            if tag in name.lower():
                path = name.replace("##?#", "\\\\?\\", 1) if name.startswith("##?#") else name
                out.append((cls, path))
    return out


def find_paths(vid=0x17CC, pid=0x1370, mi=6):
    out = []
    tag = f"vid_{vid:04x}&pid_{pid:04x}&mi_{mi:02d}"
    for gs in _interface_guids(vid, pid, mi):
        try:
            for p in _paths_for_guid(gs):
                if tag in p.lower() and p not in out:
                    out.append(p)
        except Exception:
            pass
    return out


class WinUsbPipe:
    """Ouvre MI_06 en WinUSB et écrit sur un endpoint bulk."""

    def __init__(self, path, ep=0x04, timeout_ms=2000):
        self.ep = ep
        self.h = _k32.CreateFileW(path, GENERIC_RW, FILE_SHARE_RW, None, OPEN_EXISTING, FILE_FLAGS, None)
        if not self.h or self.h == INVALID_HANDLE:
            raise OSError(f"CreateFile a échoué (erreur Windows {ctypes.get_last_error()})")
        self.wh = ctypes.c_void_p()
        if not _winusb.WinUsb_Initialize(self.h, ctypes.byref(self.wh)):
            err = ctypes.get_last_error()
            _k32.CloseHandle(self.h)
            raise OSError(f"WinUsb_Initialize a échoué (erreur Windows {err})")
        t = wt.ULONG(timeout_ms)
        _winusb.WinUsb_SetPipePolicy(self.wh, ep, PIPE_TRANSFER_TIMEOUT, ctypes.sizeof(t), ctypes.byref(t))

    def write(self, data):
        buf = ctypes.create_string_buffer(bytes(data), len(data))
        n = wt.ULONG(0)
        if not _winusb.WinUsb_WritePipe(self.wh, self.ep, buf, len(data), ctypes.byref(n), None):
            raise OSError(f"WinUsb_WritePipe a échoué (erreur Windows {ctypes.get_last_error()})")
        return n.value

    def close(self):
        try:
            if self.wh:
                _winusb.WinUsb_Free(self.wh)
        finally:
            if self.h and self.h != INVALID_HANDLE:
                _k32.CloseHandle(self.h)
            self.wh = self.h = None


def open_s8_display():
    """Retourne (WinUsbPipe | None, message)."""
    if not IS_WIN:
        return None, "pas Windows"
    guids = _interface_guids()
    if not guids:
        return None, "aucun GUID WinUSB pour MI_06 dans le registre (Zadig pas appliqué ?)"
    paths = find_paths()
    for _, p in registry_paths():
        if p not in paths:
            paths.append(p)
    for p in guessed_paths():
        if p not in paths:
            paths.append(p)
    if not paths:
        return None, f"GUID trouvés {guids} mais aucun chemin de périphérique"
    last = ""
    for p in paths:
        try:
            return WinUsbPipe(p), f"WinUSB direct : {p}"
        except OSError as e:
            last = str(e)
    return None, last
