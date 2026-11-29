"""Морской бой: сервер комнат. Python 3.10+, без зависимостей."""
import os, json, time, secrets, threading, re, sqlite3, hashlib
from contextlib import closing
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
ALLOWED_ORIGINS={'https://klasniiyparen.github.io'} | {x.strip() for x in os.environ.get('ALLOWED_ORIGINS','').split(',') if x.strip()}
WAIT_TTL=120
MAX_ROOMS=500
ROOMS={}; LOCK=threading.Lock(); TTL=24*3600
COUNTRIES={'ru','us','gb','jp','fr','de','cn','in','kr','it'}
LENS=Counter([4,3,3,2,2,2,1,1,1,1])
class Problem(Exception): pass

# Server-owned online profiles. Database may be ephemeral on free hosting.
PROFILE_DB=os.environ.get('PROFILE_DB',str(ROOT/'profiles.sqlite3'))
def db():
    conn=sqlite3.connect(PROFILE_DB,timeout=5)
    conn.row_factory=sqlite3.Row
    conn.execute('CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, secret TEXT UNIQUE NOT NULL, nick TEXT NOT NULL, wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0, rating INTEGER DEFAULT 1000, ranked INTEGER DEFAULT 0)')
    conn.execute('CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY)')
    return conn
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def identity(d, required=False):
    token=d.get('profileToken')
    if not token and not required:return None
    if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):raise Problem('Профиль недоступен. Создайте новый профиль.')
    with closing(db()) as c:
        row=c.execute('SELECT id FROM profiles WHERE secret=?',(digest(token),)).fetchone()
    if not row:raise Problem('Профиль недоступен. Создайте новый профиль.')
    return row['id']
def public_profile(row):
    return {k:row[k] for k in ('id','nick','wins','losses','rating','ranked')}
def profile_by_id(pid):
    if not pid:return None
    with closing(db()) as c:
        row=c.execute('SELECT * FROM profiles WHERE id=?',(pid,)).fetchone()
    return public_profile(row) if row else None
def profile_api(a,d):
    if a=='leaderboard':
        with closing(db()) as c:
            rows=c.execute('SELECT * FROM profiles WHERE ranked>0 ORDER BY rating DESC,wins DESC,id ASC LIMIT 100').fetchall()
        return {'players':[public_profile(r) for r in rows], 'persistent':bool(os.environ.get('PROFILE_DB'))}
    if a=='profile':
        return {'profile':profile_by_id(identity(d,True))}
    nick=d.get('nick')
    if not isinstance(nick,str) or not re.fullmatch(r'[\w -]{2,20}',nick.strip(),flags=re.UNICODE):
        raise Problem('Ник: от 2 до 20 букв, цифр, пробелов, дефисов или подчёркиваний.')
    nick=nick.strip()
    if a=='profile-create':
        token=secrets.token_urlsafe(32);pid=secrets.token_hex(8)
        with closing(db()) as c, c:
            if c.execute('SELECT COUNT(*) FROM profiles').fetchone()[0]>=10000:raise Problem('Лимит профилей достигнут.')
            c.execute('INSERT INTO profiles(id,secret,nick) VALUES(?,?,?)',(pid,digest(token),nick))
        return {'profileToken':token,'profile':profile_by_id(pid)}
    pid=identity(d,True)
    with closing(db()) as c,c:
        c.execute('UPDATE profiles SET nick=? WHERE id=?',(nick,pid))
    return {'profile':profile_by_id(pid)}
def record_result(r,w,ranked=False):
    if len(r['players'])!=2 or not r.get('started'):return
    ids=[p.get('profile') for p in r['players']]
    if not any(ids) or ids[0] and ids[0]==ids[1]:return
    with closing(db()) as c,c:
        if c.execute('INSERT OR IGNORE INTO results(id) VALUES(?)',(r['match_id'],)).rowcount!=1:return
        for i,pid in enumerate(ids):
            if pid:c.execute('UPDATE profiles SET wins=wins+?, losses=losses+? WHERE id=?',(int(i==w),int(i!=w),pid))
        # Only completed public games between two registered profiles count toward rating.
        if ranked and r.get('public') and all(ids):
            rows=[c.execute('SELECT rating FROM profiles WHERE id=?',(pid,)).fetchone() for pid in ids]
            if all(rows):
                delta=max(1,round(32*(1-1/(1+10**((rows[1-w]['rating']-rows[w]['rating'])/400)))))
                for i,pid in enumerate(ids):
                    c.execute('UPDATE profiles SET rating=MAX(0,rating+?), ranked=ranked+1 WHERE id=?',(delta if i==w else -delta,pid))

def around(n):
    y,x=divmod(n,10)
    return [r*10+c for r in range(max(0,y-1),min(10,y+2)) for c in range(max(0,x-1),min(10,x+2))]
def validate(ships):
    if not isinstance(ships,list) or len(ships)!=10: raise Problem('Нужно разместить 10 кораблей.')
    used=set(); clean=[]
    for s in ships:
        if not isinstance(s,list) or not 1<=len(s)<=4 or any(type(n)!=int or not 0<=n<100 for n in s): raise Problem('Некорректный флот.')
        s=sorted(s); n=s[0]; l=len(s)
        if not ((n%10+l<=10 and s==list(range(n,n+l))) or s==[n+i*10 for i in range(l)]): raise Problem('Некорректная форма корабля.')
        if any(used.intersection(around(c)) for c in s): raise Problem('Корабли касаются друг друга.')
        used.update(s);clean.append(s)
    if Counter(map(len,clean))!=LENS: raise Problem('Неверный состав флота.')
    return clean
def player(country,profile=None):
    if country not in COUNTRIES: raise Problem('Выберите страну.')
    return {'token':secrets.token_urlsafe(32),'country':country,'ships':None,'shots':{},'count':0,'hits':0,'profile':profile,'nick':(profile_by_id(profile) or {}).get('nick','Гость')}
def dead(p):return [s for s in (p['ships'] or []) if all(p['shots'].get(n)=='hit' for n in s)]
def snapshot(r,i):
    p=r['players'][i]; e=r['players'][1-i] if len(r['players'])==2 else None
    return {'code':r['code'],'public':r.get('public',False),'phase':r['phase'],'turn':r['turn']==i,'winner':None if r['winner'] is None else r['winner']==i,'country':p['country'],'enemyCountry':e['country'] if e else None,'enemyNick':e['nick'] if e else None,'ownNick':p['nick'],'ready':p['ships'] is not None,'enemyReady':e is not None and e['ships'] is not None,'own':{'ships':p['ships'] or [],'shots':p['shots']},'enemy':{'ships':dead(e) if e else [],'shots':e['shots'] if e else {}},'ownAlive':10-len(dead(p)),'enemyAlive':10-len(dead(e)) if e else 10,'shots':p['count'],'hits':p['hits'],'event':r['event'],'seq':r['seq']}
def api(a,d):
    now=time.time()
    for code,r in list(ROOMS.items()):
        if now-r['updated']>TTL or (r.get('public') and len(r['players'])==1 and now-r['updated']>WAIT_TTL):del ROOMS[code]
    if a in ('profile','profile-create','profile-update','leaderboard'):return profile_api(a,d)
    if a=='status':
        return {'ok':True,'version':'2.4.0','profiles':True,'waiting':sum(1 for r in ROOMS.values() if r.get('public') and len(r['players'])==1 and r['phase']=='setup')}
    if a in ('create','match'):
        p=player(d.get('country','ru'),identity(d))
        if a=='match':
            for r in ROOMS.values():
                if r.get('public') and r['phase']=='setup' and len(r['players'])==1 and not (p['profile'] and r['players'][0]['profile']==p['profile']):
                    r['players'].append(p);r['updated']=now;r['seq']+=1
                    return {'token':p['token'],'game':snapshot(r,1)}
        if len(ROOMS)>=MAX_ROOMS: raise Problem('Сервер занят. Попробуйте позже.')
        while True:
            code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
            if code not in ROOMS:break
        r={'code':code,'public':a=='match','players':[p],'phase':'setup','turn':0,'winner':None,'updated':now,'event':None,'seq':0,'started':False,'match_id':secrets.token_hex(16)};ROOMS[code]=r
        return {'token':p['token'],'game':snapshot(r,0)}
    code=str(d.get('code','')).upper();r=ROOMS.get(code)
    if not r:raise Problem('Комната не найдена или истекла.')
    if a=='join':
        if len(r['players'])!=1 or r['phase']!='setup':raise Problem('Комната уже занята.')
        p=player(d.get('country','ru'),identity(d))
        if p['profile'] and r['players'][0]['profile']==p['profile']:raise Problem('Нельзя войти в свою комнату с тем же профилем.')
        r['players'].append(p);r['updated']=now;r['seq']+=1
        return {'token':p['token'],'game':snapshot(r,1)}
    i=next((i for i,p in enumerate(r['players']) if secrets.compare_digest(p['token'],str(d.get('token','')))),None)
    if i is None:raise Problem('Нет доступа к комнате.')
    p=r['players'][i]
    if a=='ready':
        if r['phase']!='setup' or p['ships'] is not None:raise Problem('Флот уже подтверждён.')
        p['ships']=validate(d.get('ships'))
        if len(r['players'])==2 and all(q['ships'] is not None for q in r['players']):r['phase']='battle';r['turn']=secrets.randbelow(2);r['started']=True
    elif a=='fire':
        n=d.get('cell');
        if r['phase']!='battle' or r['turn']!=i:raise Problem('Сейчас не ваш ход.')
        if type(n)!=int or not 0<=n<100:raise Problem('Неверная клетка.')
        e=r['players'][1-i]
        if n in e['shots']:raise Problem('Эта клетка уже отмечена.')
        s=next((s for s in e['ships'] if n in s),None);p['count']+=1
        if s is None:e['shots'][n]='miss';result='miss';r['turn']=1-i
        else:
            e['shots'][n]='hit';p['hits']+=1;result='hit'
            if all(e['shots'].get(c)=='hit' for c in s):
                result='sunk'
                for c in s:
                    for k in around(c):e['shots'].setdefault(k,'blocked')
            if len(dead(e))==10:record_result(r,i,True);r['phase']='end';r['winner']=i
        r['seq']+=1;r['event']={'country':p['country'],'actor':i,'cell':n,'result':result}
    elif a=='leave':
        if r['phase']!='end':
            if len(r['players'])==2:record_result(r,1-i,False);r['phase']='end';r['winner']=1-i;r['seq']+=1;r['event']={'result':'leave'}
            else:del ROOMS[code]
        return {'ok':True}
    elif a!='state':raise Problem('Неизвестная операция.')
    r['updated']=now
    out=snapshot(r,i)
    if out['event'] and 'actor' in out['event']:out['event']={**out['event'],'mine':out['event']['actor']==i}
    return {'game':out}
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kw):super().__init__(*args,directory=str(ROOT),**kw)
    def cors(self):
        origin=self.headers.get('Origin')
        if origin in ALLOWED_ORIGINS:
            self.send_header('Access-Control-Allow-Origin',origin);self.send_header('Vary','Origin')
    def do_OPTIONS(self):
        if self.headers.get('Origin') not in ALLOWED_ORIGINS or not urlsplit(self.path).path.startswith('/api/'):
            self.send_error(403);return
        self.send_response(204);self.cors();self.send_header('Access-Control-Allow-Methods','POST, OPTIONS');self.send_header('Access-Control-Allow-Headers','Content-Type');self.send_header('Access-Control-Max-Age','600');self.end_headers()
    def do_GET(self):
        if urlsplit(self.path).path=='/healthz':
            self.send_response(200);self.send_header('Content-Type','text/plain');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b'ok');return
        if urlsplit(self.path).path not in ('/','/index.html','/sw.js','/manifest.webmanifest','/icon-192.png','/icon-512.png'):
            self.send_error(404);return
        super().do_GET()
    def do_POST(self):
        try:
            path=urlsplit(self.path).path
            if not re.fullmatch(r'/api/(create|join|match|status|state|ready|fire|leave|profile|profile-create|profile-update|leaderboard)',path):raise Problem('Неизвестный запрос.')
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=8192:raise Problem('Неверный размер запроса.')
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict):raise Problem('Некорректный запрос.')
            with LOCK:out=api(path.split('/')[-1],d);body=json.dumps(out,ensure_ascii=False).encode()
            status=200
        except Problem as e:status=400;body=json.dumps({'error':str(e)},ensure_ascii=False).encode()
        except (ValueError,TypeError):status=400;body=b'{"error":"Invalid request"}'
        except sqlite3.Error:status=503;body=json.dumps({'error':'База профилей временно недоступна.'},ensure_ascii=False).encode()
        self.send_response(status);self.cors();self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
if __name__=='__main__':
    port=int(os.environ.get('PORT','8080'));print(f'Морской бой: http://localhost:{port}',flush=True);ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
