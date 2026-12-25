"""Listen Up! : un petit modèle de langage répond à la question du professeur avec les mots choisis dans les répliques. Compare les tailles.
Répliques et questions inventées pour l'essai."""
import json, sys, time, urllib.request
NAMES = {'fr':'French','en':'English','es':'Spanish','de':'German','it':'Italian','pt':'Portuguese'}
SYS = ('You help a language teacher correct a listening exercise. You get lines from a video or song, the key words the teacher selected in them, '
       'and the question asked to the students. Write the model answer: one short, natural, complete sentence that answers the question, '
       'built on the key words, using only what the lines say. Adapt pronouns: the speaker is "he", "she" or "the speaker", never "I". '
       'Do not translate the lines word for word, do not add comments. Write the answer in {lang}.')
CAS = [
 ('fr', "Quel temps fait-il à Londres ?", ["often cloudy", "rains a lot"], ["It is often cloudy, and it rains a lot, but the summers can be very warm."]),
 ('en', "What is the weather like in London?", ["often cloudy", "rains a lot"], ["It is often cloudy, and it rains a lot, but the summers can be very warm."]),
 ('fr', "Quel est le métier de son frère et où travaille-t-il ?", ["mechanic", "small garage", "near the station"], ["My brother works as a mechanic in a small garage near the station."]),
 ('fr', "Pourquoi quitte-t-elle la ville ?", ["lost my job", "too expensive"], ["I lost my job in the spring,", "and the city is too expensive for me now, so I am going back to the farm."]),
 ('fr', "Que ressent le chanteur quand le bateau s'en va ?", ["empty", "waving"], ["I stood there waving at the paper boat,", "and my hands felt empty when the river turned."]),
 ('en', "How does the narrator feel at the end?", ["proud", "tired"], ["We were tired when the sun came up,", "but I was proud of every nail in that roof."]),
 ('fr', "Combien de temps dure le trajet et comment voyagent-ils ?", ["night train", "eleven hours"], ["We took the night train to the coast.", "Eleven hours, and nobody slept."]),
 ('fr', "Qui a cassé la lanterne ?", ["the baker's daughter"], ["Everyone blamed me for the lantern,", "but it was the baker's daughter who dropped it."]),
 ('es', "¿Qué hace su hermano todos los días?", ["repairs", "trucks", "every day"], ["He repairs cars, trucks and motorbikes every day of the week."]),
 ('de', "Warum kommt der Mann zu spät?", ["missed the bus", "snow"], ["There was snow on the road and I missed the bus,", "so I walked to the harbour."]),
 ('fr', "De quoi parle le personnage ?", ["agua", "montaña"], ["El agua de la montaña es tan fría que nadie se baña en junio."]),
 ('en', "What does she want to do next year?", ["ouvrir", "librairie"], ["L'année prochaine, je veux ouvrir une petite librairie près du port."]),
]
VF = ('You write true/false statements for a listening exercise. From the lines, write 4 short statements in {lang}: 2 that are true and 2 that are clearly false '
      'according to the lines. Each statement is about a fact stated in the lines, never word for word. Answer with JSON only: '
      '[{{"s": "...", "t": true}}, ...]')
def ask(sys_, user, n=120):
    body = {'messages': [{'role':'system','content':sys_},{'role':'user','content':user}], 'temperature': 0.2, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}
    r = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
    t = time.time(); j = json.loads(urllib.request.urlopen(r, timeout=600).read()); return j['choices'][0]['message']['content'].strip(), time.time() - t, j.get('usage')
for lang, q, w, lines in CAS:
    a, t, u = ask(SYS.format(lang=NAMES[lang]), 'Lines:\n' + '\n'.join(lines) + '\nKey words: ' + ' / '.join(w) + '\nQuestion: ' + q)
    print(f'REPONSE [{lang}] {q} -> {a}   ({t:.1f} s)', flush=True)
T = ["We took the night train to the coast.", "Eleven hours, and nobody slept.", "My sister had packed nine sandwiches and one umbrella.", "When we arrived, the sea was grey but the market was already open.", "We bought oranges from an old sailor who had never learned to swim."]
for lang in ('fr', 'en'):
    a, t, u = ask(VF.format(lang=NAMES[lang]), 'Lines:\n' + '\n'.join(T), 400); print(f'VRAI-FAUX [{lang}] {a}   ({t:.1f} s)', flush=True)
