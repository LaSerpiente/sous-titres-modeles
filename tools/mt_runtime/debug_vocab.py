"""MADLAD-400 par le moteur du lecteur (mt_server.py), sur des phrases inventées."""
import json
import subprocess
import sys

p = subprocess.Popen([sys.executable, 'tools/mt_runtime/mt_server.py', sys.argv[1]], stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, text=True, encoding='utf-8')
print(p.stdout.readline(), flush=True)
for i, (t, s, g) in enumerate([('Wake us up when the storm is over', 'en', 'fr'), ('Can you check the oil and the tyres, please?', 'en', 'fr'),
                                ('Der Motor macht ein komisches Geräusch, wenn ich bremse', 'de', 'pt'),
                                ('Cierra la puerta, hace frío', 'es', 'it'), ('Ferme la porte, il gèle ici', 'fr', 'en')]):
    p.stdin.write(json.dumps({'id': i, 'text': t, 'src': s, 'tgt': g}) + '\n')
    p.stdin.flush()
    print(t, '->', p.stdout.readline().strip(), flush=True)
