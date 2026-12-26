from prospects import *
import urllib.request,json,contextlib
import os,sqlite3,ssl,smtplib,imaplib,email,email.policy,email.utils,hashlib,hmac,time,secrets,re,threading,base64
from email.message import EmailMessage
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import HTMLResponse,Response
from pathlib import Path
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
env=os.environ.get
sender='info@ventario.eu'
db=sqlite3.connect(env('DB_PATH','pilot.db'),check_same_thread=False)
db.row_factory=sqlite3.Row
db.execute("create table if not exists letters(id integer primary key, company text, addr text unique, subject text, body text, status text, mid text, replies integer default 0, stamp text)")
db.executescript('''
create table if not exists cursors(c text,i integer,step integer,primary key(c,i));
create table if not exists discovered(c text,i integer,addr text unique,url text);
create table if not exists origins(addr text primary key,c text,i integer,url text);
create table if not exists suppressed(addr text primary key);
create table if not exists approved(addr text primary key,proof text);
''')
lock=threading.Lock()
sessions={}
tries={}
def check(ok,code=400):
 if not ok:raise HTTPException(code)
def valid(r):return sessions.get(r.cookies.get('sid'),0)>time.time()
@app.middleware('http')
async def headers(r,call):
 res=await call(r)
 res.headers.update({'Cache-Control':'no-store','X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'"})
 return res
@app.get('/')
def home():
 page=Path('index.html').read_text()
 if env('MAIL_PASSWORD') and env('IMAP_HOST'):
  page=page.replace('Sandučić je u pripremi. Još ne primamo upite.','')
 else:
  page=re.sub('href="mailto:[^"]+"','aria-disabled="true"',page)
  page=page.replace('Pošaljite nam djelatnost, regiju i najmanju vrijednost projekta koja vas zanima.', 'Za ogledni pregled bit će dovoljni djelatnost, regija i najmanja vrijednost projekta koja vas zanima.')
 return HTMLResponse(page)
@app.get('/lake.webp')
def lake():return Response(base64.b64decode(Path('lake.txt').read_text()),media_type='image/webp')
@app.get('/vlasnik')
def panel(request:Request):
 return HTMLResponse(Path('panel.html' if valid(request) else 'login.html').read_text())
@app.post('/api/{action}')
def run(action:str,request:Request,data:dict):
 check(request.headers.get('x-ventario')=='1',403)
 with lock:
  if action=='login':
   now=time.time()
   ip=request.client.host
   tries[ip]=[x for x in tries.get(ip,[]) if x>now-300]
   check(len(tries[ip])<8,429)
   tries[ip].append(now)
   salt,digest=env('OWNER_HASH','-:-').split(':')
   got=hashlib.scrypt(str(data['pass']).encode(),salt=salt.encode(),n=32768,r=8,p=2,maxmem=67108864).hex()
   check(hmac.compare_digest(got,digest) and data['user']=='ventario',401)
   sid=secrets.token_urlsafe(32)
   sessions[sid]=now+28800
   res=Response('true')
   res.set_cookie('sid',sid,httponly=True,secure=bool(env('RENDER')),samesite='strict',max_age=28800)
   return res
  check(valid(request),401)
  if action=='logout':
   sessions.pop(request.cookies.get('sid'),None)
   return True
  key=env('BREVO_KEY')
  ready=bool(env('MAIL_PASSWORD') and env('IMAP_HOST') and (key or env('SMTP_HOST')))
  msg=''
  if action in ('backup','restore'):
   secret=env('OWNER_HASH').encode()
   if action=='backup':
    payload=json.dumps({t:[list(x) for x in db.execute('select * from '+t)] for t in ['letters','origins','approved','suppressed','discovered','cursors']})
    return dict(data=payload,signature=hmac.new(secret,payload.encode(),'sha256').hexdigest())
   raw=data.get('data','')
   check(raw and hmac.compare_digest(hmac.new(secret,raw.encode(),'sha256').hexdigest(),data.get('signature','')))
   saved=json.loads(raw)
   with db:
    for t in ['origins','approved','suppressed','discovered','cursors']:
     for row in saved.get(t,[]):
      db.execute('insert or ignore into '+t+' values('+','.join('?'*len(row))+')',row)
    for row in saved['letters']:
     if row[5]!='draft':
      db.execute("delete from letters where addr=? and status='draft'",(row[2],))
     db.execute("insert or ignore into letters(company,addr,subject,body,status,mid,replies,stamp) values(?,?,?,?,?,?,?,?)",row[1:])
    db.execute('delete from approved where addr in (select addr from suppressed)')
    db.execute("delete from letters where status='draft' and addr in (select addr from suppressed)")
   msg='Kopija spojena s trenutnim podacima. Odjave imaju prednost.'
  if action=='import':
   count,skip=load_csv(db,data['csv'])
   msg=f'Dodano u bazu: {count}. Preskočeno: {skip} (duplikati, blokirane ili neispravne adrese).'
  if action in ('auto','lookup'):
   c=data.get('country','')
   i=int(data.get('sector',-1))
   check((not c or c in MARKETS) and -1<=i<len(SECTORS))
   if action=='lookup':
    cursor=db.execute('select step from cursors where c=? and i=?',(c,i)).fetchone()
    page=cursor[0] if cursor else 0
    check(env('BRAVE_KEY') and c and i>=0)
    try:
     found=list(discover(c,i,page))
     with db:
      db.executemany('insert or ignore into discovered values(?,?,?,?)',found)
      db.execute('insert or replace into cursors values(?,?,?)',(c,i,page+1))
     return dict(ok=True,added=len(found))
    except Exception:return dict(ok=False)
   else:
    n=int(data['n'])
    check(n>0)
    candidates=eligible(db,c,i)[:n]
    with db:
     for code,idx,addr,url in candidates:
      name,subj,body=offer(code,idx,addr)
      db.execute("insert into letters(company,addr,subject,body,status) values(?,?,?,?,'draft')",(name,addr,subj,body))
      db.execute("insert or replace into origins values(?,?,?,?)",(addr,code,idx,url))
    msg=f'Izrađeno {len(candidates)} od {n} nacrta.'+(' Nema više novih kontakata za ove filtre.' if len(candidates)<n else '')
  if action in ('approve','suppress'):
   addresses={a.strip().lower() for a in data['addresses'].splitlines() if a.strip()}
   count=0
   with db:
    for a in addresses:
     if not re.fullmatch(r'[a-z0-9._+%-]+@[a-z0-9.-]+[.][a-z]{2,}',a):continue
     if action=='suppress':
      db.execute("insert or ignore into suppressed values(?)",(a,))
      db.execute("delete from approved where addr=?",(a,))
      db.execute("delete from letters where addr=? and status='draft'",(a,))
     else:
      proof=data['proof'].strip()
      check(len(proof)>=5 and data.get('consent')==True)
      if db.execute('select 1 from suppressed where addr=?',(a,)).fetchone():continue
      db.execute("insert or replace into approved values(?,?)",(a,proof))
     count+=1
   msg=f'Evidentirano adresa: {count}.'
  if action=='generate':
   n=int(data['n'])
   check(n>0)
   count=0
   with db:
    for line in data['lines'].splitlines():
     if count>=n:break
     fields=[s.strip() for s in line.split(';')]
     if len(fields)!=3:continue
     name,addr,field=fields
     addr=addr.lower()
     if not name or not field or not re.fullmatch(r'[a-z0-9._+%-]+@[a-z0-9.-]+\.[a-z]{2,}',addr):continue
     if db.execute('select 1 from suppressed where addr=?',(addr,)).fetchone():continue
     subject=f'Poslovne prilike za {name}'
     body=f"""Poštovani,

ja sam Lukas iz Ventarija. Za {name} predlažem kratak pregled novih natječaja i privatnih investicija iz područja koje vas zanima ({field}).

Uz svaku priliku naveli bismo izvor, rok ako je objavljen i kome se možete javiti. Najavljene projekte odvajamo od otvorenih poziva.

Mogu li vam poslati besplatan ogledni pregled? Dovoljno je da mi napišete koje regije pokrivate.

Srdačan pozdrav,
Lukas Hmelina | Ventario
{sender}

Ako ne želite daljnje poruke, odgovorite s „Odjava”."""
     count+=db.execute("insert or ignore into letters(company,addr,subject,body,status) values(?,?,?,?,'draft')",(name,addr,subject,body)).rowcount
   msg=f'Izrađeno {count} od {n}. Preskočeni su duplikati i nepotpuni retci.'
  if action=='save':
   check(data['subject'].strip() and data['body'].strip() and not re.search('[\r\n]',data['subject']))
   with db:db.execute("update letters set subject=?,body=? where id=? and status='draft'",(data['subject'],data['body'],data['id']))
  if action=='delete':
   with db:db.execute("delete from letters where id=? and status='draft'",(data['id'],))
  if action=='send':
   check(ready and data.get('confirm')==True and len(data.get('ids',[]))==1)
   check(db.execute("select 1 from letters join approved using(addr) where id=? and status='draft' and addr=? and addr not in (select addr from suppressed)",(data['ids'][0],data.get('address'))).fetchone(),409)
   sent=0
   try:
    with (contextlib.nullcontext() if key else smtplib.SMTP_SSL(env('SMTP_HOST'),465,context=ssl.create_default_context(),timeout=15)) as smtp:
     if smtp:smtp.login(sender,env('MAIL_PASSWORD'))
     for id in dict.fromkeys(data['ids']):
      row=db.execute("select * from letters where id=? and status='draft'",(id,)).fetchone()
      if not row:continue
      m=EmailMessage()
      m['From']='Lukas | Ventario <'+sender+'>'
      m['To']=row['addr']
      m['Subject']=row['subject']
      m['Date']=email.utils.formatdate(localtime=True)
      m['Message-ID']=email.utils.make_msgid(domain='ventario.eu')
      m.set_content(row['body'])
      with db:db.execute("update letters set mid=?,status='check' where id=?",(str(m['Message-ID']),id))
      if key:
       payload={'sender':{'name':'Lukas | Ventario','email':sender},'to':[{'email':row['addr']}],'subject':row['subject'],'textContent':row['body']}
       req=urllib.request.Request('https://api.brevo.com/v3/smtp/email',data=json.dumps(payload).encode(),headers={'api-key':key,'Content-Type':'application/json'})
       with urllib.request.urlopen(req,timeout=15) as res:mid=json.load(res)['messageId']
       with db:db.execute('update letters set mid=? where id=?',(mid,id))
      else:smtp.send_message(m)
      with db:db.execute("update letters set status='sent',stamp=datetime('now') where id=?",(id,))
      sent+=1
    msg=f'Poslužitelj prihvatio {sent} poruka.'
   except Exception:msg=f'Prihvaćeno {sent}. Slanje prekinuto. Provjerite uslugu slanja i poruke nepoznatog statusa.'
  if action=='sync':
   check(ready)
   try:
    hits={}
    with imaplib.IMAP4_SSL(env('IMAP_HOST'),ssl_context=ssl.create_default_context(),timeout=15) as im:
     im.login(sender,env('MAIL_PASSWORD'))
     im.select('INBOX',readonly=True)
     ids=im.search(None,'ALL')[1][0].split()
     for i in range(0,len(ids),80):
      for item in im.fetch(b','.join(ids[i:i+80]),'(BODY.PEEK[HEADER.FIELDS (IN-REPLY-TO REFERENCES AUTO-SUBMITTED FROM)])')[1]:
       if not isinstance(item,tuple):continue
       m=email.message_from_bytes(item[1],policy=email.policy.default)
       if m.get('Auto-Submitted','no')!='no' or email.utils.parseaddr(m.get('From',''))[1]==sender:continue
       for mid in set(re.findall(r'<[^<>]+>',str(m.get('References',''))+' '+str(m.get('In-Reply-To','')))):
        hits[mid]=hits.get(mid,0)+1
    with db:
     db.execute('update letters set replies=0')
     db.executemany('update letters set replies=? where mid=?',[(v,k) for k,v in hits.items()])
    msg='Ulazna pošta provjerena.'
   except Exception:msg='Provjera nije uspjela. Provjerite IMAP.'
  recs=[dict(r) for r in db.execute("""select letters.*,origins.c,origins.i,origins.url,approved.proof from letters left join origins using(addr) left join approved using(addr) order by id desc""")]
  if action=='send':return dict(sent=sent,msg=msg)
  return dict(rows=recs,ready=ready,temp=not env('DB_PATH'),msg=msg,regions=MARKETS,sectors=SECTORS,live=bool(env('BRAVE_KEY')),available=[[x[0],x[1]] for x in eligible(db)],blocked=[x[0] for x in db.execute("select addr from suppressed")])
