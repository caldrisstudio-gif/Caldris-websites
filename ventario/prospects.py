import os,json,re,urllib.request,urllib.parse,html,itertools
MARKETS=dict(zip('hr rs ba me si mk bg ro al gr tr xk'.split(),['Hrvatska','Srbija','BiH','Crna Gora','Slovenija','Sjeverna Makedonija','Bugarska','Rumunjska','Albanija','Grčka','Turska','Kosovo']))
TERMS={"hr":["građevinska tvrtka visokogradnja","opremanje hotela namještaj","strojarske instalacije klimatizacija","čišćenje poslovnih prostora","izvođenje elektroinstalacija","solarne elektrane montaža","proizvodnja alu pvc stolarije","protupožarna zaštita sustavi","uređenje zelenih površina hortikultura","metalne konstrukcije proizvodnja"],"rs":["građevinska firma visokogradnja","opremanje hotela nameštaj","klimatizacija ventilacija","čišćenje poslovnog prostora","elektroinstalacije","solarne elektrane ugradnja","proizvodnja alu pvc stolarije","protivpožarna zaštita sistemi","uređenje zelenih površina hortikultura","čelične konstrukcije proizvodnja"],"ba":["građevinska firma visokogradnja","opremanje hotela namještaj","klimatizacija ventilacija","čišćenje poslovnih prostora","elektroinstalacije","solarne elektrane montaža","proizvodnja alu pvc stolarije","protupožarna zaštita sustavi","uređenje zelenih površina hortikultura","metalne konstrukcije proizvodnja"],"me":["građevinska firma visokogradnja","opremanje hotela namještaj","klimatizacija ventilacija","čišćenje poslovnih prostora","elektroinstalacije","solarne elektrane ugradnja","proizvodnja alu pvc stolarije","protivpožarna zaštita sistemi","uređenje zelenih površina hortikultura","čelične konstrukcije proizvodnja"],"si":["gradbeno podjetje gradbeništvo","oprema hotelov pohištvo","strojne inštalacije klimatizacija","čiščenje poslovnih prostorov","elektroinštalacije","sončne elektrarne montaža","proizvodnja pvc okna","požarna zaščita sistemi","urejanje okolice vrtnarstvo","jeklene konstrukcije proizvodnja"],"mk":["градежна компанија високоградба","опремување хотели мебел","климатизација вентилација","чистење деловни простории","електрични инсталации","фотоволтаични централи монтажа","пвц прозорци производство","противпожарна заштита системи","хортикултура уредување дворови","челични конструкции производство"],"bg":["строителна компания строителство","хотелско обзавеждане","климатизация вентилация","почистване на офиси","електроинсталации","соларни системи монтаж","пвц дограма производство","пожароизвестяване системи","озеленяване поддръжка","метални конструкции производство"],"ro":["firma constructii civile","mobilier hotelier","instalatii climatizare","curatenie birouri","instalatii electrice","instalare panouri fotovoltaice","producător tâmplărie pvc","sisteme detectie incendiu","amenajari spatii verzi","producator structuri metalice"],"al":["kompani ndërtimi","mobilim hotelesh","sisteme kondicionimi","pastrim zyrash","instalime elektrike","instalim panele diellore","prodhim dritare pvc","sisteme kundër zjarrit","mirëmbajtje hapësira të gjelbra","konstruksione metalike prodhim"],"gr":["κατασκευαστική εταιρεία","εξοπλισμός ξενοδοχείων","κλιματισμός εξαερισμός","καθαρισμός γραφείων","ηλεκτρολογικές εγκαταστάσεις","φωτοβολταϊκά εγκατάσταση","κουφώματα αλουμινίου κατασκευή","συστήματα πυρασφάλειας","κατασκευή κήπων","μεταλλικές κατασκευές"],"tr":["inşaat şirketi","otel mobilyaları","havalandırma sistemleri","ofis temizliği","elektrik tesisatı","güneş enerjisi kurulumu","pvc pencere üretimi","yangın söndürme sistemleri","peyzaj uygulama","çelik konstrüksiyon imalat"],"xk":["Kosovo Prishtina kompani ndërtimi","Kosovo mobilim hotelesh","Prishtina klimatizim","Prishtina pastrim zyrash","Kosovo instalime elektrike","instalim panele diellore","prodhim dritare pvc","sisteme kundër zjarrit","mirëmbajtje hapësira të gjelbra","konstruksione metalike prodhim"]}
CITIES={"hr":"Zagreb Split Rijeka Osijek Zadar Varaždin Pula Dubrovnik","rs":"Beograd Novi_Sad Niš Kragujevac Subotica Čačak","ba":"Sarajevo Banja_Luka Mostar Tuzla Zenica Bijeljina","me":"Podgorica Budva Tivat Nikšić Bar","si":"Ljubljana Maribor Celje Koper Kranj","mk":"Скопје Битола Охрид Тетово","bg":"София Варна Пловдив Бургас Русе","ro":"Bucuresti Cluj Timisoara Iasi Brasov","al":"Tiranë Durrës Vlorë Shkodër","gr":"Αθήνα Θεσσαλονίκη Πάτρα Ηράκλειο","tr":"İstanbul Edirne Tekirdağ Kırklareli","xk":"Prishtina Prizren Pejë Ferizaj"}
SECTORS=['Građevina','Opremanje hotela','Klimatizacija i ventilacija','Čišćenje poslovnih prostora','Elektroinstalacije','Solarne elektrane','Aluminijska i PVC stolarija','Zaštita od požara','Hortikultura','Metalne konstrukcije']
import base64,gzip,csv,io,functools
@functools.lru_cache(maxsize=1)
def seed():
 extra=os.getenv('VENTARIO_PLUS')
 more=json.loads(gzip.decompress(base64.b64decode(extra))) if extra else []
 return json.loads(os.getenv('VENTARIO_DIRECTORY','[]'))+more
def discover(c,i,page):
 cities=CITIES[c].replace('_','~').split()
 place=cities[page%len(cities)].replace('~',' ')
 page=(page//len(cities))%10
 q=TERMS[c][i]+' '+place+(' site:'+c if c!='xk' else '')+' contact email'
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
def load_csv(db,raw):
 stream=io.StringIO(raw.lstrip('\ufeff'))
 first=stream.readline()
 delim=max([';',',','\t'],key=first.count)
 stream.seek(0)
 used={row[2].split('@')[-1] for row in seed()}
 used.update(r[0].lower().split('@')[-1] for r in db.execute('select addr from letters union select addr from suppressed union select addr from discovered'))
 count=skip=0
 with db:
  for row in csv.reader(stream,delimiter=delim):
   if not row or row[0].lower().strip() in ('tržište','country','država'):continue
   try:
    country,section,addr,url=[x.strip() for x in row]
    country=country.lower()
    addr=addr.lower()
    section=int(section)-1 if section.isdigit() else SECTORS.index(section)
    host=addr.split('@')[-1]
    website=urllib.parse.urlparse(url)
    if country not in MARKETS or not 0<=section<len(SECTORS) or host in used or not re.fullmatch('[a-z]+@[a-z0-9.-]+[.][a-z]{2,}',addr) or website.scheme not in ('http','https') or website.username or (website.hostname or '').removeprefix('www.')!=host:
     skip+=1
     continue
    db.execute('insert or ignore into discovered values(?,?,?,?)',(country,section,addr,url))
    used.add(host)
    count+=1
   except (ValueError,IndexError):skip+=1
 return count,skip
def eligible(db,c='',i=-1):
 used={x[0].lower().split('@')[-1] for x in db.execute('select addr from letters union select addr from suppressed')}
 groups={k:[] for k in MARKETS}
 for country,sector,addr,url in seed()+[list(x) for x in db.execute('select * from discovered')]:
  host=addr.split('@')[-1]
  if host in used or (c and country!=c) or (i!=-1 and i!=sector):continue
  if not re.fullmatch('[a-z]+@[a-z0-9.-]+[.][a-z]{2,}',addr) or not url.startswith(('https://','http://')):continue
  used.add(host)
  groups[country].append([country,sector,addr,url])
 for code,g in groups.items():
  buckets=[[] for _ in SECTORS]
  for entry in g:buckets[entry[1]].append(entry)
  groups[code]=[entry for pack in itertools.zip_longest(*buckets) for entry in pack if entry]
 return [r for batch in itertools.zip_longest(*groups.values()) for r in batch if r]
# Categories describe client activities, not a promise of an open contract.
def offer(c,i,addr):
 host=addr.split('@')[1]
 name=host.split('.')[0].replace('-',' ').title()
 topic=TERMS[c][i]
 if c in ['hr','ba','me','rs']:
  topic=SECTORS[i].lower()
  ex=['izgradnju i obnovu objekata','opremanje hotelskih soba i zajedničkih prostora','ugradnju sustava grijanja i ventilacije','redovito čišćenje poslovnih objekata','elektroinstalacijske radove na novim objektima','ugradnju solarnih elektrana','ugradnju aluminijske i PVC stolarije','ugradnju sustava zaštite od požara','uređenje i održavanje zelenih površina','izradu i montažu metalnih konstrukcija'][i]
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
  ex=['building and renovation','hotel furniture and fit-out','heating and ventilation','commercial cleaning','electrical installation','solar installation','window and door installation','fire protection','landscaping','structural steel'][i]
  subj=f'{name} | {ex.capitalize()} projects in Croatia'
  body=f"""Hello,

I’m Lukas from Ventario. Would your team be interested in a short list of {ex} projects in Croatia?

I can put together a free sample with source links and deadlines, separating open tenders from early investment announcements. Which regions in Croatia would be relevant to you?

Best regards,
Lukas Hmelina | Ventario
info@ventario.eu

To opt out, reply “Unsubscribe”."""
 return name,subj,body
