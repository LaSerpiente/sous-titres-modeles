"""Contrôle indépendant des traductions : sens (retraduction par MADLAD-400, puis comparaison LaBSE), orthographe et grammaire (LanguageTool ou Hunspell).
Entrée : textes.json, [[jeu, numéro, français, anglais, {langue: texte}], …]. Usage : python verifie.py <étape> <langues…>, étapes traduit, compare, corrige
l'une après l'autre, chacune dans son programme (8 Go de mémoire). Sortie : le journal, en base64, à la fin de « compare » (sans correcteur) et de « corrige »."""
import base64, gzip, json, re, subprocess, sys
from pathlib import Path
E_, LL = (sys.argv[1:2] or [''])[0], sys.argv[2:]
CFG = {'nom': 'Cartouche', 'prix_jour': '3 €', 'prix_semaine': '7 €', 'prix_mois': '9 €', 'prix_an': '79 €'}
def net(s):
    s = re.sub(r'<br/?>', ' ', s); s = re.sub(r'<[^>]+>', '', s)
    return re.sub(r'\{\{(\w+)\}\}', lambda m: CFG.get(m[1], '10'), s).strip()
res = lambda l: Path(f'/tmp/verif-{l}.json')
def sort(l, R):
    b = base64.b64encode(gzip.compress(json.dumps(R, ensure_ascii=False).encode())).decode()
    print('LANGUE', l); print('DEBUT', len(R))
    for i in range(0, len(b), 3000): print('@@' + b[i:i + 3000])
    print('FIN', flush=True)
if E_ == 'traduit':
    import ctranslate2, sentencepiece as spm
    from huggingface_hub import snapshot_download
    T0 = json.loads((Path(__file__).parent / 'textes.json').read_text())
    m = snapshot_download('santhosh/madlad400-3b-ct2'); sp = spm.SentencePieceProcessor(m + '/sentencepiece.model')
    tr = ctranslate2.Translator(m, device='cpu', compute_type='int8', intra_threads=0)
    for L in LL:
        R = [dict(j=j, n=n, f=net(f), e=net(e or ''), t=net(t[L]), b='', g=[]) for j, n, f, e, t in T0 if t.get(L)]
        parts, ou = [], []
        for i, r in enumerate(R):
            for p in [x for x in re.split(r'(?<=[.!?。！？।])\s*(?=\S)' if L in ('zh', 'ja') else r'(?<=[.!?।])\s+(?=\S)', r['t']) if x.strip()] or [r['t']]: parts.append(p); ou.append(i)
        out = tr.translate_batch([sp.encode('<2en> ' + p, out_type=str) for p in parts], max_batch_size=600, batch_type='tokens', beam_size=2, max_decoding_length=250, repetition_penalty=1.1)
        for i, o in zip(ou, out): R[i]['b'] = (R[i]['b'] + ' ' + sp.decode(o.hypotheses[0])).strip()
        res(L).write_text(json.dumps(R, ensure_ascii=False)); print('TRADUIT', L, len(R), flush=True)
if E_ == 'compare':
    from sentence_transformers import SentenceTransformer
    s = SentenceTransformer('sentence-transformers/LaBSE')
    for L in LL:
        R = json.loads(res(L).read_text()); em = lambda k: s.encode([r[k] or ' ' for r in R], normalize_embeddings=True, batch_size=16)
        F, E, T, B = map(em, 'fetb')
        for i, r in enumerate(R): r['s1'], r['s2'] = round(float(F[i] @ T[i]), 3), round(float(E[i] @ B[i]), 3)
        res(L).write_text(json.dumps(R, ensure_ascii=False)); sort(L, R)
if E_ == 'corrige':
    LT = {'da': 'da-DK', 'gl': 'gl-ES', 'sk': 'sk-SK', 'sl': 'sl-SI', 'lt': 'lt-LT', 'ar': 'ar', 'ca': 'ca-ES', 'de': 'de-DE', 'el': 'el-GR', 'en': 'en-GB', 'es': 'es', 'fa': 'fa', 'it': 'it', 'ja': 'ja-JP', 'nl': 'nl', 'pl': 'pl-PL', 'pt': 'pt-PT', 'ro': 'ro-RO', 'ru': 'ru-RU', 'sv': 'sv', 'uk': 'uk-UA', 'zh': 'zh-CN'}
    for L in LL:
        R = json.loads(res(L).read_text())
        try:
            if L in LT:
                import language_tool_python as ltp
                t = ltp.LanguageTool(LT[L])
                for r in R: r['g'] = [[getattr(x, 'rule_id', None) or x.ruleId, r['t'][x.offset:x.offset + (getattr(x, 'error_length', None) or x.errorLength)], x.replacements[:3], x.message[:110]] for x in t.check(r['t'])]
                t.close()
            else:
                for r in R:
                    o = subprocess.run(['hunspell', '-d', {'cs': 'cs_CZ', 'hu': 'hu_HU', 'bg': 'bg_BG', 'hr': 'hr_HR', 'et': 'et_EE', 'lv': 'lv_LV', 'sl': 'sl_SI', 'sk': 'sk_SK', 'da': 'da_DK', 'no': 'nb_NO', 'gl': 'gl_ES', 'id': 'id_ID', 'vi': 'vi_VN', 'tr': 'tr_TR', 'he': 'he', 'hi': 'hi_IN', 'ko': 'ko_KR', 'th': 'th_TH'}.get(L, 'fr'), '-l'], input=r['t'], text=True, capture_output=True).stdout.split()
                    r['g'] = [['mot', w, [], ''] for w in dict.fromkeys(o) if not re.fullmatch(r"[A-Za-z0-9'’.!?-]+", w) or L not in ('he', 'hi', 'ko', 'th', 'bg')]
        except Exception as x: print('correcteur', repr(x))
        sort(L, R)
