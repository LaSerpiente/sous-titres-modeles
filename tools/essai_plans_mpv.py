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
def img(lab, x):
    d = 'img/' + lab; os.makedirs(d, exist_ok=True); run('IMAGE ' + lab, {'vo': 'image', 'vo-image-format': 'jpg', 'vo-image-outdir': d, **x}, 60, 160); g = glob.glob(d + '/*'); print('   fichiers', len(g), os.path.getsize(g[0]) if g else None)
S = {'vd-lavc-skipframe': 'nonref', 'vd-lavc-skiploopfilter': 'all', 'vd-lavc-fast': 'yes'}
for k, f in (('fps', 'fps=fps=2'), ('framestep', 'framestep=step=12'), ('framestep1', 'framestep=12'), ('framerate', 'framerate=fps=2'), ('scale', 'scale=w=32:h=18'), ('scale2', 'scale=32:18'), ('select', "select=expr='not(mod(n\\,12))'"), ('thumbnail', 'thumbnail=n=12'), ('zscale', 'zscale=w=32:h=18')):
    img(k, {'vf': f'lavfi=[{f}]'})
img('sstep', {'sstep': '0.5'}); img('sstepnonref', {'sstep': '0.5', **S}); img('sstepcles', {'sstep': '0.5', 'hr-seek': 'no'})
# Rendu logiciel : mpv écrit lui-même l'image réduite en mémoire
class Par(C.Structure): _fields_ = [('type', C.c_int), ('data', C.c_void_p)]
m.mpv_render_context_create.argtypes = [C.POINTER(C.c_void_p), C.c_void_p, C.POINTER(Par)]
m.mpv_render_context_render.argtypes = [C.c_void_p, C.POINTER(Par)]; m.mpv_render_context_update.argtypes = [C.c_void_p]; m.mpv_render_context_update.restype = C.c_uint64; m.mpv_render_context_free.argtypes = [C.c_void_p]
m.mpv_get_property.argtypes = [C.c_void_p, C.c_char_p, C.c_int, C.c_void_p]
def sw(lab, x):
    h = m.mpv_create(); base = {'config': 'no', 'terminal': 'no', 'load-scripts': 'no', 'idle': 'yes', 'aid': 'no', 'sid': 'no', 'hwdec': 'no', 'untimed': 'yes', 'start': '60', 'end': '160', 'vo': 'libmpv', 'framedrop': 'no', 'video-timing-offset': '0', 'sws-scaler': 'area', 'sws-fast': 'yes', **x}
    for k, v in base.items(): m.mpv_set_option_string(h, k.encode(), v.encode())
    m.mpv_initialize(h); r = C.c_void_p(); api = C.c_char_p(b'sw'); p = (Par * 2)(Par(1, C.cast(api, C.c_void_p)), Par(0, None))
    print(lab, 'rendu', m.mpv_render_context_create(C.byref(r), h, p)); size = (C.c_int * 2)(32, 18); fmt = C.c_char_p(b'rgb0'); st = C.c_size_t(128); buf = C.create_string_buffer(128 * 18 + 64); zero = C.c_int(0)
    q = (Par * 6)(Par(17, C.cast(size, C.c_void_p)), Par(18, C.cast(fmt, C.c_void_p)), Par(19, C.cast(C.pointer(st), C.c_void_p)), Par(20, C.cast(buf, C.c_void_p)), Par(12, C.cast(C.pointer(zero), C.c_void_p)), Par(0, None))
    t = time.time(); m.mpv_command(h, (C.c_char_p * 3)(b'loadfile', video.encode(), None)); n = 0; seen = []; pos = C.c_double()
    while time.time() - t < 200:
        e = m.mpv_wait_event(h, 0).contents
        if e.id == 7: break
        if m.mpv_render_context_update(r) & 1:
            rc = m.mpv_render_context_render(r, q); n += 1; m.mpv_get_property(h, b'time-pos', 5, C.byref(pos)); seen.append((round(pos.value, 2), rc, sum(buf.raw[:2304]) // 2304))
        else: time.sleep(.0005)
    d = time.time() - t; m.mpv_render_context_free(r); m.mpv_terminate_destroy(h); print(lab, f'{d:.1f}s', n, 'images', seen[:8], seen[-3:], flush=True)
sw('SW complet', {}); sw('SW nonref', S); sw('SW sstep', {'sstep': '0.5'}); sw('SW sstep nonref', {'sstep': '0.5', **S}); sw('SW clés', {'vd-lavc-skipframe': 'nonkey'})
