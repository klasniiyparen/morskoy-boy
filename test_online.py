import unittest, tempfile, os, threading, json, urllib.request, urllib.error
import server
FLEET=[[0,1,2,3],[5,6,7],[20,21,22],[24,25],[27,28],[40,41],[43],[45],[47],[49]]
class OnlineTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        server.PROFILE_DB=os.path.join(self.temp.name,'test.sqlite')
        server.ROOMS.clear()
        self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.base='http://127.0.0.1:'+str(self.http.server_port)
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.thread.join();self.temp.cleanup()
    def call(self,a,**d):
        req=urllib.request.Request(self.base+'/api/'+a,json.dumps(d).encode(),{'Content-Type':'application/json','Origin':'https://klasniiyparen.github.io'})
        with urllib.request.urlopen(req,timeout=4) as r:
            self.assertEqual(r.headers.get('Access-Control-Allow-Origin'),'https://klasniiyparen.github.io')
            return json.load(r)
    def two(self,public):
        profiles=[self.call('profile-create',nick=n) for n in ('Alpha','Bravo')]
        t=[p['profileToken'] for p in profiles]
        a=self.call('match' if public else 'create',country='ru',profileToken=t[0])
        if public:b=self.call('match',country='gb',profileToken=t[1])
        else:b=self.call('join',country='gb',code=a['game']['code'],profileToken=t[1])
        self.assertEqual(a['game']['code'],b['game']['code'])
        p=[{'code':a['game']['code'],'token':x['token']} for x in [a,b]]
        for q in p:self.call('ready',ships=FLEET,**q)
        g=[self.call('state',**q)['game'] for q in p]
        self.assertTrue(all(x['phase']=='battle' for x in g))
        self.assertEqual(sum(x['turn'] for x in g),1)
        self.assertEqual(g[0]['enemy']['ships'],[])
        self.assertEqual(g[0]['enemyNick'],'Bravo')
        w=0 if g[0]['turn'] else 1
        with self.assertRaises(urllib.error.HTTPError):self.call('fire',cell=0,**p[1-w])
        # A miss passes control, then opponent misses back; complete full fleet.
        self.call('fire',cell=99,**p[w])
        self.assertTrue(self.call('state',**p[1-w])['game']['turn'])
        self.call('fire',cell=99,**p[1-w])
        for ship in FLEET:
            for cell in ship:self.call('fire',cell=cell,**p[w])
        g=[self.call('state',**q)['game'] for q in p]
        self.assertTrue(g[w]['winner']);self.assertFalse(g[1-w]['winner'])
        self.assertEqual(g[w]['hits'],20)
        self.assertEqual(self.call('profile',profileToken=t[w])['profile']['wins'],1)
        self.assertEqual(self.call('profile',profileToken=t[1-w])['profile']['losses'],1)
        top=self.call('leaderboard')['players']
        self.assertEqual(len(top),2 if public else 0)
        if public:self.assertEqual(top[0]['rating'],1016)
        self.call('state',**p[w])
        self.assertEqual(self.call('profile',profileToken=t[w])['profile']['wins'],1)
    def test_private(self):self.two(False)
    def test_public(self):self.two(True)
    def test_profile_security(self):
        p=self.call('profile-create',nick='Test')
        with self.assertRaises(urllib.error.HTTPError):self.call('profile-update',nick='Other',profileToken='x')
        updated=self.call('profile-update',nick='New name',profileToken=p['profileToken'])
        self.assertEqual(updated['profile']['nick'],'New name')
        self.assertEqual(self.call('profile',profileToken=p['profileToken'])['profile']['nick'],'New name')
if __name__=='__main__':unittest.main()
