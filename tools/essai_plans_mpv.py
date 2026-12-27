"""Le libmpv livré avec le logiciel sait-il donner de toutes petites images d'une vidéo, vite ? Trois façons essayées."""
import ctypes as C, os, sys, time, glob
dll, video = sys.argv[1:3]; os.add_dll_directory(os.path.dirname(os.path.abspath(dll))) if hasattr(os, 'add_dll_directory') else None
m = C.CDLL(os.path.abspath(dll)); m.mpv_create.restype = C.c_void_p; m.mpv_error_string.restype = C.c_char_p
class Ev(C.Structure): _fields_ = [('id', C.c_int), ('err', C.c_int), ('ud', C.c_uint64), ('data', C.c_void_p)]
class Log(C.Structure): _fields_ = [('prefix', C.c_char_p), ('level', C.c_char_p), ('text', C.c_char_p)]
m.mpv_wait_event.restype = C.POINTER(Ev); m.mpv_wait_event.argtypes = [C.c_void_p, C.c_double]
m.mpv_set_option_string.argtypes = [C.c_void_p, C.c_char_p, C.c_char_p]; m.mpv_initialize.argtypes = [C.c_void_p]; m.mpv_command.argtypes = [C.c_void_p, C.POINTER(C.c_char_p)]
m.mpv_request_log_messages.argtypes = [C.c_void_p, C.c_char_p]; m.mpv_terminate_destroy.argtypes = [C.c_void_p]
def run(name, opts, a, b):
    h = m.mpv_create(); base = {'config': 'no', 'terminal': 'no', 'load-scripts': 'no', 'ytdl': 'no', 'idle': 'yes', 'keep-open': 'no', 'aid': 'no', 'sid': 'no', 'hwdec': 'no', 'untimed': 'yes', 'start': str(a), 'end': str(b), 'framedrop': 'no', 'osd-level': '0'}
    base.update(opts); bad = [k for k, v in base.items() if m.mpv_set_option_string(h, k.encode(), v.encode()) < 0]
    print(name, 'init', m.mpv_initialize(h), 'options refusées', bad); m.mpv_request_log_messages(h, b'info')
    t = time.time(); m.mpv_command(h, (C.c_char_p * 3)(b'loadfile', video.encode(), None)); logs = []
    while time.time() - t < 400:
        e = m.mpv_wait_event(h, 1).contents
        if e.id == 2: x = C.cast(e.data, C.POINTER(Log)).contents; logs.append(f'{x.prefix.decode()}: {x.text.decode(errors="replace").strip()}')
        if e.id == 7: break
    m.mpv_terminate_destroy(h); d = time.time() - t
    print(name, f'{d:.1f}s', len(logs), 'lignes', logs[:6], logs[-3:], flush=True); return d
os.makedirs('img', exist_ok=True)
F = 'lavfi=[fps=2,scale=32:18:flags=area]'
for lab, x in (('complet', {}), ('nonref', {'vd-lavc-skipframe': 'nonref', 'vd-lavc-skiploopfilter': 'all', 'vd-lavc-fast': 'yes'}), ('cles', {'vd-lavc-skipframe': 'nonkey', 'vd-lavc-skiploopfilter': 'all'})):
    r = f'{lab}.raw'; run('ENCODE ' + lab, {'o': r, 'of': 'rawvideo', 'ovc': 'rawvideo', 'vf': F + ',format=rgb24', **x}, 60, 260); print('   taille', os.path.getsize(r) if os.path.exists(r) else None, 'images', (os.path.getsize(r) if os.path.exists(r) else 0) / (32 * 18 * 3))
    d = 'img/' + lab; os.makedirs(d, exist_ok=True); run('IMAGE ' + lab, {'vo': 'image', 'vo-image-format': 'png', 'vo-image-outdir': d, 'vo-image-png-compression': '1', 'vf': F, **x}, 60, 260); g = glob.glob(d + '/*'); print('   fichiers', len(g), os.path.getsize(g[0]) if g else None)
run('SCDET', {'vo': 'null', 'vf': 'lavfi=[scdet=t=12]'}, 60, 260)
run('SHOWINFO', {'vo': 'null', 'vf': "lavfi=[select='gt(scene,0.3)',showinfo]"}, 60, 260)
