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
replace("${get(ONLINE_KEY)?'<div class=\"resume\">'+btn('Вернуться в онлайн-комнату','online-resume','wide')+'</div>':''}","")
replace("${btn('Как установить на iPhone','install','wide')}","")
replace("${btn('Профиль','profile-open','wide')}${btn('Топ игроков','profile-top','wide')}","")
replace("${btn('Штаб игрока','hq-open','wide')}","")
replace('◉ Онлайн и офлайн','◉ Полностью офлайн')
replace('Совет: в карьере XP начисляется за победы и потопленные корабли, а в онлайн-режиме можно быстро вернуться в комнату с главного экрана.','В карьере XP начисляется за победы и потопленные корабли.')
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
replace('</style>', '''@media(pointer:coarse) and (orientation:landscape){.screen-home .modegrid{grid-template-rows:repeat(2,minmax(0,1fr))}.screen-home .home-links .btn:last-child{display:block}.screen-home .home-links{grid-template-columns:1fr}}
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
