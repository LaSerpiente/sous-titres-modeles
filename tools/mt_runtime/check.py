"""Vérifie un module converti avec mt_server.py : quelques phrases inventées, réponses affichées et écrites."""
import json
import subprocess
import sys

model, src, tgt, dest = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
SENT = {
    'en': ['Wake us up when the storm is over', 'Can you check the oil and the tyres, please?', 'I put these shoes on to run faster'],
    'fr': ['Réveille-nous quand l\'orage sera passé', 'Le moteur fait un bruit bizarre quand je freine', 'Ferme la porte, il gèle ici'],
    'es': ['Despiértanos cuando pase la tormenta', 'El motor hace un ruido raro cuando freno', 'Cierra la puerta, hace frío'],
    'it': ['Svegliaci quando sarà finito il temporale', 'Il motore fa un rumore strano quando freno', 'Chiudi la porta, qui si gela'],
    'de': ['Weck uns, wenn das Gewitter vorbei ist', 'Der Motor macht ein komisches Geräusch, wenn ich bremse', 'Mach die Tür zu'],
    'pt': ['Acorda a gente quando a tempestade passar', 'O motor faz um barulho estranho quando eu freio', 'Fecha a porta'],
}
p = subprocess.Popen([sys.executable, 'tools/mt_runtime/mt_server.py', model], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     text=True, encoding='utf-8')
first = json.loads(p.stdout.readline())
assert first.get('ready'), first
res = []
for i, s in enumerate(SENT[src]):
    p.stdin.write(json.dumps({'id': i, 'text': s, 'src': src, 'tgt': tgt}) + '\n')
    p.stdin.flush()
    r = json.loads(p.stdout.readline())
    print(s, '->', r, flush=True)
    assert r.get('text'), r
    res.append({'src': s, 'out': r['text']})
p.stdin.close()
json.dump(res, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
