from pathlib import Path
root=Path(__file__).resolve().parent.parent
dst=root/'ios'/'Assets'
dst.mkdir(exist_ok=True)
h=(root/'index.html').read_text(encoding='utf-8')
h=h.replace('data-action="online"><span class="symbol">','data-action="nearby-open"><span class="symbol">',1).replace('Онлайн-дуэль</b><span class="muted">Игроки мира','Bluetooth-дуэль</b><span class="muted">Два телефона',1)
(dst/'index.html').write_text(h,encoding='utf-8')
