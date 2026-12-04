"""Barra delle applicazioni di Windows: Jarvis si apre nello stesso pulsante del collegamento (non con l'icona di Python)."""
import os
import threading
import time
from pathlib import Path

ID = "Jarvis.Assistente.Personale"
ICO = Path(__file__).parent / "jarvis.ico"


def prepara():
    """Da chiamare prima di creare la finestra: da ora Windows riconosce il programma come 'Jarvis', non come Python."""
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ID)
    except Exception as e:
        print("(barra:", e, ")")


def _cartelle():
    app = os.environ.get("APPDATA", "")
    ut = Path(os.path.expanduser("~"))
    return [Path(app) / "Microsoft/Internet Explorer/Quick Launch/User Pinned/TaskBar",
            ut / "Desktop", ut / "OneDrive/Desktop", Path(app) / "Microsoft/Windows/Start Menu/Programs",
            Path(app) / "Microsoft/Windows/Start Menu/Programs/Startup"]


def collegamenti():
    """Dice ai collegamenti 'Jarvis' (barra, desktop, menu Start) che sono la stessa applicazione."""
    try:
        from win32com.propsys import propsys, pscon
    except Exception:
        return 0
    n = 0
    for c in _cartelle():
        try:
            for p in c.glob("*.lnk"):
                if "jarvis" not in p.stem.lower():
                    continue
                try:
                    s = propsys.SHGetPropertyStoreFromParsingName(str(p), None, 2, propsys.IID_IPropertyStore)
                    s.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(ID))
                    s.Commit()
                    n += 1
                except Exception:
                    continue
        except Exception:
            continue
    return n


def mostra_esistente(titolo="Jarvis"):
    """Se Jarvis e' gia' aperto (anche nascosto nell'area di notifica) lo porta davanti, invece di aprirne un secondo."""
    try:
        import win32con
        import win32gui
        h = win32gui.FindWindow(None, titolo)
        if h:
            win32gui.ShowWindow(h, win32con.SW_SHOW)
            win32gui.ShowWindow(h, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(h)
            return True
    except Exception:
        pass
    return False


def _ricordo_avvio(h):
    """Dice a Windows come riaprire Jarvis: cosi' anche il pulsante fissato dalla finestra apre il programma giusto."""
    try:
        import sys
        from win32com.propsys import propsys, pscon
        app = str(Path(__file__).parent / "app.py")
        exe = sys.executable
        if exe.lower().endswith("python.exe"):
            exe = exe[:-10] + "pythonw.exe"
        s = propsys.SHGetPropertyStoreForWindow(h, propsys.IID_IPropertyStore)
        s.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(ID))
        s.SetValue(pscon.PKEY_AppUserModel_RelaunchCommand, propsys.PROPVARIANTType(f'"{exe}" "{app}"'))
        s.SetValue(pscon.PKEY_AppUserModel_RelaunchDisplayNameResource, propsys.PROPVARIANTType("Jarvis"))
        s.SetValue(pscon.PKEY_AppUserModel_RelaunchIconResource, propsys.PROPVARIANTType(str(ICO) + ",0"))
        s.Commit()
    except Exception as e:
        print("(barra ricordo:", e, ")")


def icona_finestra(titolo="Jarvis"):
    """L'icona di Jarvis sulla finestra (e sul pulsante in barra), al posto di quella di Python."""
    def lavoro():
        try:
            import win32con
            import win32gui
        except Exception:
            return
        for _ in range(60):
            try:
                h = win32gui.FindWindow(None, titolo)
                if h:
                    for dim, kind in ((32, win32con.ICON_BIG), (16, win32con.ICON_SMALL)):
                        ico = win32gui.LoadImage(0, str(ICO), win32con.IMAGE_ICON, dim, dim, win32con.LR_LOADFROMFILE)
                        win32gui.SendMessage(h, win32con.WM_SETICON, kind, ico)
                    _ricordo_avvio(h)
                    return
            except Exception:
                pass
            time.sleep(0.5)
    threading.Thread(target=lavoro, daemon=True).start()


def avvia():
    prepara()
    threading.Thread(target=collegamenti, daemon=True).start()
