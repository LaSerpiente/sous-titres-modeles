"""Windows : le moteur publié démarre par des tubes, sans console, et répond."""
import subprocess, time, urllib.request, sys, threading
p = subprocess.Popen(['moteur/llama-server.exe','-m','m.gguf','-c','8192','-np','1','-t','4','--host','127.0.0.1','--port','8099','--no-webui','--jinja'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
out = []
threading.Thread(target=lambda: [out.append(l) for l in p.stdout], daemon=True).start()
t = time.time()
while True:
    try:
        if urllib.request.urlopen('http://127.0.0.1:8099/health', timeout=2).status == 200: break
    except Exception: pass
    if p.poll() is not None or time.time() - t > 180: print('MOTEUR ECHEC', p.poll(), b''.join(out[-20:])); sys.exit(1)
    time.sleep(.3)
print(f'MOTEUR PRET en {time.time()-t:.1f} s, {len(out)} lignes de journal lues', flush=True)
r = subprocess.run([sys.executable, 'tools/essai_llm.py']); p.kill(); sys.exit(r.returncode)
