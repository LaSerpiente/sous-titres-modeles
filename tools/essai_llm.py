"""Listen Up! : un petit modèle de langage répond à la question du professeur avec les mots choisis dans les répliques. Compare les tailles.
Répliques et questions inventées pour l'essai."""
import json, sys, time, urllib.request
NAMES = {'fr':'French','en':'English','es':'Spanish','de':'German','it':'Italian','pt':'Portuguese'}
SYS = ("""You write the model answer of a listening exercise, for a language teacher.
You get the lines the students hear, the key elements the teacher picked in them (with their meaning), and the teacher's question.
Rules:
- Answer the question directly, in ONE short, natural, grammatical sentence in {lang}.
- Use every key element, expressed in {lang}; never leave a word in another language.
- Say only what the lines say. If the speaker says "I", write about the speaker in the third person; follow the question for he/she.
- Never repeat the question. No comment, no quotation marks.""")
EX = [("Lines:\nI bought an old boat because I wanted to leave the island.\nKey elements: bought an old boat = acheter un vieux bateau; leave the island = quitter l'île\nQuestion: Pourquoi a-t-il acheté un bateau ?\nLanguage: French", "Il a acheté un vieux bateau parce qu'il voulait quitter l'île."),
      ("Lines:\nMy hands were shaking when they called my name.\nKey elements: hands were shaking\nQuestion: How does the speaker feel?\nLanguage: English", "The speaker feels nervous: their hands were shaking when their name was called.")]
GL = {'often cloudy':'souvent nuageux','rains a lot':'pleuvoir beaucoup','mechanic':'mécanicien','small garage':'petit garage','near the station':'près de la gare','lost my job':'perdre son travail','too expensive':'trop cher','empty':'vide','waving':'faire signe de la main','night train':'train de nuit','eleven hours':'onze heures',"the baker's daughter":'la fille du boulanger','agua':'eau','montaña':'montagne'}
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
VF = ("""You write true/false statements for a listening exercise, in {lang} only.
From the lines, write exactly 4 short statements about different facts: 2 true ones, reworded, and 2 false ones, where one detail contradicts the lines.
Write about the people in the third person. One statement per line, each starting with "TRUE: " or "FALSE: ". Nothing else.""")
def ask(sys_, user, n=120):
    ex = [m for q, r in (EX if n == 120 else []) for m in ({'role':'user','content':q}, {'role':'assistant','content':r})]
    body = {'messages': [{'role':'system','content':sys_}, *ex, {'role':'user','content':user}], 'temperature': 0.2, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}
    r = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
    t = time.time(); j = json.loads(urllib.request.urlopen(r, timeout=600).read()); return j['choices'][0]['message']['content'].strip(), time.time() - t, j.get('usage')
for lang, q, w, lines in CAS:
    a, t, u = ask(SYS.format(lang=NAMES[lang]), 'Lines:\n' + '\n'.join(lines) + '\nKey elements: ' + '; '.join(x + (' = ' + GL[x] if lang == 'fr' and x in GL else '') for x in w) + '\nQuestion: ' + q + '\nLanguage: ' + NAMES[lang])
    print(f'REPONSE [{lang}] {q} -> {a}   ({t:.1f} s)', flush=True)
T = ["We took the night train to the coast.", "Eleven hours, and nobody slept.", "My sister had packed nine sandwiches and one umbrella.", "When we arrived, the sea was grey but the market was already open.", "We bought oranges from an old sailor who had never learned to swim."]
for lang in ('fr', 'en'):
    a, t, u = ask(VF.format(lang=NAMES[lang]), 'Lines:\n' + '\n'.join(T), 400); print(f'VRAI-FAUX [{lang}] {a}   ({t:.1f} s)', flush=True)
