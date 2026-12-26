import os,json,re,urllib.request,urllib.parse,html,itertools
MARKETS=dict(zip('hr rs ba me si mk bg ro al gr tr xk'.split(),['Hrvatska','Srbija','BiH','Crna Gora','Slovenija','Sjeverna Makedonija','Bugarska','Rumunjska','Albanija','Grčka','Turska · Istanbul','Kosovo']))
TERMS={"hr":["građevinska tvrtka visokogradnja","opremanje hotela namještaj","strojarske instalacije klimatizacija","čišćenje poslovnih prostora","izvođenje elektroinstalacija"],"rs":["građevinska firma visokogradnja","opremanje hotela nameštaj","klimatizacija ventilacija","čišćenje poslovnog prostora","elektroinstalacije"],"ba":["građevinska firma visokogradnja","opremanje hotela namještaj","klimatizacija ventilacija","čišćenje poslovnih prostora","elektroinstalacije"],"me":["građevinska firma visokogradnja","opremanje hotela namještaj","klimatizacija ventilacija","čišćenje poslovnih prostora","elektroinstalacije"],"si":["gradbeno podjetje gradbeništvo","oprema hotelov pohištvo","strojne inštalacije klimatizacija","čiščenje poslovnih prostorov","elektroinštalacije"],"mk":["градежна компанија високоградба","опремување хотели мебел","климатизација вентилација","чистење деловни простории","електрични инсталации"],"bg":["строителна компания строителство","хотелско обзавеждане","климатизация вентилация","почистване на офиси","електроинсталации"],"ro":["firma constructii civile","mobilier hotelier","instalatii climatizare","curatenie birouri","instalatii electrice"],"al":["kompani ndërtimi","mobilim hotelesh","sisteme kondicionimi","pastrim zyrash","instalime elektrike"],"gr":["κατασκευαστική εταιρεία","εξοπλισμός ξενοδοχείων","κλιματισμός εξαερισμός","καθαρισμός γραφείων","ηλεκτρολογικές εγκαταστάσεις"],"tr":["İstanbul inşaat şirketi","İstanbul otel mobilyaları","İstanbul havalandırma sistemleri","İstanbul ofis temizliği","İstanbul elektrik tesisatı"],"xk":["Kosovo Prishtina kompani ndërtimi","Kosovo mobilim hotelesh","Prishtina klimatizim","Prishtina pastrim zyrash","Kosovo instalime elektrike"]}
SECTORS=['Građevina','Opremanje hotela','Klimatizacija i ventilacija','Čišćenje poslovnih prostora','Elektroinstalacije']
def seed():
 return json.loads(os.getenv('VENTARIO_DIRECTORY','[]'))
def discover(c,i,page):
 q=TERMS[c][i]+(' site:'+c if c!='xk' else '')+' contact email'
 url='https://api.search.brave.com/res/v1/web/search?'+urllib.parse.urlencode(dict(q=q,count=20,offset=page,text_decorations='false'))
 req=urllib.request.Request(url,headers={'Accept':'application/json','X-Subscription-Token':os.environ['BRAVE_KEY']})
 with urllib.request.urlopen(req,timeout=10) as res:items=json.load(res).get('web',{}).get('results',[])
 for x in items:
  u=x.get('url','')
  host=(urllib.parse.urlparse(u).hostname or '').removeprefix('www.')
  if not u.startswith('https://') or not host or len(u)>350:continue
  desc=html.unescape(x.get('description','')).lower()
  match=re.search(r'(?<![\w.+-])(info|office|kontakt|contact|prodaja|sales|ured|komercijala|upiti|ponude|bilgi|iletisim|vanzari|ofis|mail)@'+re.escape(host)+r'(?![\w.-])',desc)
  if match:yield c,i,match.group(),u
def eligible(db,c='',i=-1):
 used={x[0].lower().split('@')[-1] for x in db.execute('select addr from letters union select addr from suppressed')}
 groups={k:[] for k in MARKETS}
 for country,sector,addr,url in seed()+[list(x) for x in db.execute('select * from discovered')]:
  host=addr.split('@')[-1]
  if host in used or (c and country!=c) or (i!=-1 and i!=sector):continue
  if not re.fullmatch('[a-z]+@[a-z0-9.-]+[.][a-z]{2,}',addr) or not url.startswith(('https://','http://')):continue
  used.add(host)
  groups[country].append([country,sector,addr,url])
 for g in groups.values():g.sort(key=lambda x:(x[1] not in [0,1,2,4],x[1]))
 return [r for batch in itertools.zip_longest(*groups.values()) for r in batch if r]
# Categories describe client activities, not a promise of an open contract.
def offer(c,i,addr):
 host=addr.split('@')[1]
 name=host.split('.')[0].replace('-',' ').title()
 topic=TERMS[c][i]
 if c in ['hr','ba','me','rs']:
  topic=SECTORS[i].lower()
  ex=['izgradnju i obnovu objekata','opremanje hotelskih soba i zajedničkih prostora','ugradnju sustava grijanja i ventilacije','redovito čišćenje poslovnih objekata','elektroinstalacijske radove na novim objektima'][i]
  subj=f'Upit za {name} | {topic}'
  body=f"""Poštovani,

ja sam Lukas iz Ventarija. Bi li vam koristio kratak pregled projekata u Hrvatskoj koji uključuju {ex}?

Za vaš tim mogu pripremiti besplatan primjer s rokovima i izvornim objavama. Otvorene natječaje prikazujemo odvojeno od najavljenih privatnih ulaganja.

Ako ste zainteresirani, koje regije pokrivate?

Srdačan pozdrav,
Lukas Hmelina | Ventario
info@ventario.eu

Za odjavu odgovorite s „Odjava”."""
  if c in ['me','rs']:
   body=body.replace('natječaje','tendere').replace('sustava','sistema').replace('redovito','redovno').replace('regije','regione').replace('primjer','primer' if c=='rs' else 'primjer').replace('zainteresirani','zainteresovani')
 else:
  ex=['building and renovation','hotel furniture and fit-out','heating and ventilation','commercial cleaning','electrical installation'][i]
  subj=f'{name} | {ex.capitalize()} projects in Croatia'
  body=f"""Hello,

I’m Lukas from Ventario. Would your team be interested in a short list of {ex} projects in Croatia?

I can put together a free sample with source links and deadlines, separating open tenders from early investment announcements. Which regions in Croatia would be relevant to you?

Best regards,
Lukas Hmelina | Ventario
info@ventario.eu

To opt out, reply “Unsubscribe”."""
 return name,subj,body
