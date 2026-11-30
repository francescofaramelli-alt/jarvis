"""Canale degli eventi: il cuore di Jarvis avvisa la grafica di cio' che succede.

Se nessuno e' in ascolto (versione da terminale) non succede nulla.
"""

_ascoltatori = []


def sottoscrivi(funzione):
    _ascoltatori.append(funzione)


def emetti(tipo, **dati):
    for f in list(_ascoltatori):
        try:
            f(tipo, dati)
        except Exception:
            pass
