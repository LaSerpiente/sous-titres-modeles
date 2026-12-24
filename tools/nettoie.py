"""Signes que les Wiktionnaires ajoutent et que personne n'écrit : accent tonique du russe et de l'ukrainien (кора́бль), voyelles brèves
de l'arabe, points-voyelles de l'hébreu."""
import re
_SIGNES = re.compile('[\u0300\u0301](?![\u0370-\u03ff])|[\u064b-\u065f\u0670\u0591-\u05bd\u05bf\u05c1-\u05c7]')
_CIBLE = re.compile('[\u0400-\u04ff\u0590-\u06ff]')


def nu(w):
    return _SIGNES.sub('', w) if w and _CIBLE.search(w) else w
