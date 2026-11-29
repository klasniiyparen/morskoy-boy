from pathlib import Path
import re, shutil
root=Path(__file__).resolve().parents[1]
out=root/'android/app/src/main/assets'
out.mkdir(parents=True,exist_ok=True)
s=(root/'index.html').read_text(encoding='utf-8')
def replace(a,b):
    global s
    if a not in s: raise RuntimeError('Missing source anchor: '+a[:80])
    s=s.replace(a,b,1)
def remove(pattern):
    global s
    s,n=re.subn(pattern,'',s,count=1,flags=re.S)
    if n!=1: raise RuntimeError('Missing pattern: '+pattern)
remove(r'<button class="panel mode online-mode" data-action="online">.*?</button>')
replace("${hasOnline?btn('Онлайн-комната','online-resume','wide'):''}","")
remove(r'<button type="button" id="header-profile".*?</button>')
replace("+btn('Как установить на iPhone','install','wide')","")
remove(r'<button class="btn home-shortcut" data-action="profile-top">.*?</button>')
remove(r'<button class="btn home-shortcut" data-action="hq-open">.*?</button>')
replace("if(a.startsWith('training-'))return trainingAction(a);","")
replace("trainingAuthorized=false;$('#modal').classList.add('hidden')","$('#modal').classList.add('hidden')")
replace("state.mode==='bot'&&!!state.trainingUsed&&!!state.trainingReveal","false")
remove(r'/\* Local-only practice tools\..*?(?=const touchScreen=)')
replace('МОРСКОЙ БОЙ · 1.0 · МИРОВОЙ ФЛОТ · ONLINE / OFFLINE','МОРСКОЙ БОЙ · 1.0 · ANDROID')
replace('NAVAL / ONLINE & OFFLINE','NAVAL / OFFLINE')
remove(r'<link rel="manifest"[^>]*>')
remove(r'<link rel="apple-touch-icon"[^>]*>')
remove(r'<script>if\("serviceWorker" in navigator.*?</script>')
a=s.index('async function requestNet(')
b=s.index('async function onlineCheck(',a)
s=s[:a]+"async function requestNet(){throw Error('В этой версии доступна только офлайн-игра.')}\n"+s[b:]
replace('</style>', '''#app.screen-home>.modegrid{grid-template-columns:repeat(2,minmax(0,1fr))!important;grid-template-rows:minmax(0,1fr)!important}#app.screen-home>.home-links{grid-template-columns:repeat(2,minmax(0,1fr))!important}
</style>''')
# Native back: return from modal or save current game and return to home.
replace('home();})();',"""document.addEventListener('android-back',()=>{if(!$('#modal').classList.contains('hidden'))close();else if(state)action('menu');});
home();})();""")
assert 'trainingPinScreen' not in s and 'data-action="online"' not in s
(out/'index.html').write_text(s,encoding='utf-8')
res=root/'android/app/src/main/res/drawable-nodpi'
res.mkdir(parents=True,exist_ok=True)
shutil.copyfile(root/'icon-512.png',res/'app_icon.png')
print('Android offline assets prepared')
