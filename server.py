"""Морской бой: сервер комнат. Python 3.10+, без зависимостей."""
import os, json, time, secrets, threading, re
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
ROOMS={}; LOCK=threading.Lock(); TTL=24*3600
COUNTRIES={'ru','us','gb','jp','fr','de','cn','in','kr','it'}
LENS=Counter([4,3,3,2,2,2,1,1,1,1])
class Problem(Exception): pass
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
def player(country):
    if country not in COUNTRIES: raise Problem('Выберите страну.')
    return {'token':secrets.token_urlsafe(32),'country':country,'ships':None,'shots':{},'count':0,'hits':0}
def dead(p):return [s for s in (p['ships'] or []) if all(p['shots'].get(n)=='hit' for n in s)]
def snapshot(r,i):
    p=r['players'][i]; e=r['players'][1-i] if len(r['players'])==2 else None
    return {'code':r['code'],'phase':r['phase'],'turn':r['turn']==i,'winner':None if r['winner'] is None else r['winner']==i,'country':p['country'],'enemyCountry':e['country'] if e else None,'ready':p['ships'] is not None,'enemyReady':e is not None and e['ships'] is not None,'own':{'ships':p['ships'] or [],'shots':p['shots']},'enemy':{'ships':dead(e) if e else [],'shots':e['shots'] if e else {}},'ownAlive':10-len(dead(p)),'enemyAlive':10-len(dead(e)) if e else 10,'shots':p['count'],'hits':p['hits'],'event':r['event'],'seq':r['seq']}
def api(a,d):
    now=time.time()
    for code,r in list(ROOMS.items()):
        if now-r['updated']>TTL:del ROOMS[code]
    if a=='create':
        if len(ROOMS)>=500: raise Problem('Сервер занят. Попробуйте позже.')
        p=player(d.get('country','ru'))
        while True:
            code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
            if code not in ROOMS:break
        r={'code':code,'players':[p],'phase':'setup','turn':0,'winner':None,'updated':now,'event':None,'seq':0};ROOMS[code]=r
        return {'token':p['token'],'game':snapshot(r,0)}
    code=str(d.get('code','')).upper();r=ROOMS.get(code)
    if not r:raise Problem('Комната не найдена или истекла.')
    if a=='join':
        if len(r['players'])!=1 or r['phase']!='setup':raise Problem('Комната уже занята.')
        p=player(d.get('country','ru'));r['players'].append(p);r['updated']=now
        return {'token':p['token'],'game':snapshot(r,1)}
    i=next((i for i,p in enumerate(r['players']) if secrets.compare_digest(p['token'],str(d.get('token','')))),None)
    if i is None:raise Problem('Нет доступа к комнате.')
    p=r['players'][i]
    if a=='ready':
        if r['phase']!='setup' or p['ships'] is not None:raise Problem('Флот уже подтверждён.')
        p['ships']=validate(d.get('ships'))
        if len(r['players'])==2 and all(q['ships'] is not None for q in r['players']):r['phase']='battle';r['turn']=secrets.randbelow(2)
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
            if len(dead(e))==10:r['phase']='end';r['winner']=i
        r['seq']+=1;r['event']={'country':p['country'],'actor':i,'cell':n,'result':result}
    elif a=='leave':
        if r['phase']!='end':
            if len(r['players'])==2:r['phase']='end';r['winner']=1-i;r['seq']+=1;r['event']={'result':'leave'}
            else:del ROOMS[code]
        return {'ok':True}
    elif a!='state':raise Problem('Неизвестная операция.')
    r['updated']=now
    out=snapshot(r,i)
    if out['event'] and 'actor' in out['event']:out['event']={**out['event'],'mine':out['event']['actor']==i}
    return {'game':out}
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kw):super().__init__(*args,directory=str(ROOT),**kw)
    def do_GET(self):
        if urlsplit(self.path).path not in ('/','/index.html','/sw.js','/manifest.webmanifest','/icon-192.png','/icon-512.png'):
            self.send_error(404);return
        super().do_GET()
    def do_POST(self):
        try:
            path=urlsplit(self.path).path
            if not re.fullmatch(r'/api/(create|join|state|ready|fire|leave)',path):raise Problem('Неизвестный запрос.')
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=8192:raise Problem('Неверный размер запроса.')
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict):raise Problem('Некорректный запрос.')
            with LOCK:out=api(path.split('/')[-1],d);body=json.dumps(out,ensure_ascii=False).encode()
            status=200
        except Problem as e:status=400;body=json.dumps({'error':str(e)},ensure_ascii=False).encode()
        except (ValueError,TypeError):status=400;body=b'{"error":"Invalid request"}'
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
if __name__=='__main__':
    port=int(os.environ.get('PORT','8080'));print(f'Морской бой: http://localhost:{port}',flush=True);ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
