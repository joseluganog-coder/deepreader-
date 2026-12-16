import time, functools, os, sys, json, re, zipfile, io, subprocess, hashlib, textwrap, tempfile
from pathlib import Path
from html.parser import HTMLParser
import fitz
from PIL import Image
ROOT=Path(os.environ.get('DEEPREADER_BOOKS','/roms/books')); ROOT.mkdir(parents=True,exist_ok=True)
STATE=ROOT/'.deepreader'; STATE.mkdir(exist_ok=True)
EXT=set('pdf epub mobi azw3 fb2 xps oxps djvu doc docx odt txt rtf md cbz cbr cbt cb7 html htm xhtml jpg jpeg png bmp webp gif tiff zip rar 7z'.split())
IMAGES=set('jpg jpeg png bmp webp gif tiff'.split())
class HTML(HTMLParser):
 def __init__(self): super().__init__(); self.parts=[]; self.skip=0
 def handle_starttag(self,t,a):
  if t in ('script','style'): self.skip+=1
  if t in ('p','div','br','h1','h2','h3','li','tr'): self.parts.append('\n')
 def handle_endtag(self,t):
  if t in ('script','style'): self.skip=max(0,self.skip-1)
 def handle_data(self,d):
  if not self.skip:self.parts.append(d)
def html(s):
 p=HTML(); p.feed(s); return ''.join(p.parts)
def natural(s):return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)',s)]
def decode(b):
 for enc in ('utf-8-sig','cp1252','latin1'):
  try:return b.decode(enc)
  except UnicodeError:pass
class Book:
 def __init__(self,p):
  self.p=p; self.ext=p.suffix.lower()[1:]; self.doc=None; self.archive=None; self.names=[]; self.text=None; self.temp=None
  e=self.ext
  if e in ('txt','md','html','htm','xhtml','docx','odt','rtf','doc'):
   if e in ('docx','odt'):
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(p) as z: root=ET.fromstring(z.read('word/document.xml' if e=='docx' else 'content.xml'))
    self.text='\n'.join(''.join(n.itertext()) for n in root.iter() if n.tag.split('}')[-1]=='p')
   elif e in ('rtf','doc'):
    cmd=['unrtf','--text',str(p)] if e=='rtf' else ['antiword',str(p)]
    self.text=decode(subprocess.check_output(cmd,timeout=60))
   else:
    self.text=decode(p.read_bytes()); self.text=html(self.text) if e in ('html','htm','xhtml') else self.text
  elif e in IMAGES:self.names=[str(p)]
  elif e in ('cbz','zip','cbr','rar','cbt','cb7','7z'):
   if zipfile.is_zipfile(p):
    self.archive=zipfile.ZipFile(p); self.names=sorted([n for n in self.archive.namelist() if Path(n).suffix.lower()[1:] in IMAGES],key=natural)
   else:
    self.names=sorted([n for n in decode(subprocess.check_output(['bsdtar','-tf',str(p)],timeout=60)).splitlines() if Path(n).suffix.lower()[1:] in IMAGES],key=natural)
  elif e=='djvu':
   self.temp=tempfile.TemporaryDirectory(); out=Path(self.temp.name)/'book.pdf'; subprocess.run(['ddjvu','-format=pdf',str(p),str(out)],check=True,timeout=180); self.doc=fitz.open(out)
  elif e=='azw3':self.doc=fitz.open(str(p),filetype='mobi')
  else:self.doc=fitz.open(str(p))
  if self.doc is not None and self.doc.needs_pass:raise ValueError('Documento protegido por senha')
  if self.text is None and not self.doc and not self.names:raise ValueError('Nenhuma página encontrada')
 def close(self):
  if self.doc:self.doc.close()
  if self.archive:self.archive.close()
  if self.temp:self.temp.cleanup()
 def count(self):return len(self.doc) if self.doc else len(self.names)
 def image(self,i,w,h,zoom,rotation,crop):
  if self.doc:
   p=self.doc[i]; r=p.rect; clip=None
   if crop:
    blocks=p.get_text('blocks'); boxes=[fitz.Rect(b[:4]) for b in blocks if b[4].strip()]
    if boxes:
     clip=boxes[0]
     for b in boxes[1:]:clip|=b
     clip=clip+(-8,-8,8,8); clip &= r
     if clip.is_empty:clip=None
   r=clip or r; scale=min(w/r.width,h/r.height)*zoom if rotation%180==0 else min(w/r.height,h/r.width)*zoom
   scale=min(scale,3000/max(r.width,r.height)); pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale).prerotate(rotation),clip=clip,alpha=False); return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
  n=self.names[i]
  if self.archive:
   if self.archive.getinfo(n).file_size>80*1024*1024:raise ValueError('Imagem grande demais')
   data=self.archive.read(n)
  elif self.ext in IMAGES:data=self.p.read_bytes()
  else:data=subprocess.check_output(['bsdtar','-xOf',str(self.p),'--',n],timeout=30)
  with Image.open(io.BytesIO(data)) as im:
   im=im.convert('RGB').rotate(-rotation,expand=True); im.thumbnail((min(3000,int(w*zoom)),min(3000,int(h*zoom)))); return im.copy()
 def extract(self):return self.text if self.text is not None else '\n\n'.join(p.get_text() for p in self.doc) if self.doc else ''

def main():
 import pygame as pg
 pg.display.init(); pg.font.init(); pg.joystick.init(); screen=pg.display.set_mode((640,480),pg.FULLSCREEN); pg.mouse.set_visible(False)
 for i in range(pg.joystick.get_count()):pg.joystick.Joystick(i).init()
 clock=pg.time.Clock(); statefile=STATE/'progress.json'
 try: saved=json.loads(statefile.read_text())
 except Exception:saved={}
 cfg=saved.setdefault('_settings',{'theme':0,'size':23,'manga':False,'auto':0,'crop':False}); cfg.setdefault('brightness',100); cfg.setdefault('spacing',5); cfg.setdefault('margin',24); cfg.setdefault('covers',True); themes=[((18,22,20),(232,239,232),(91,201,135)),((237,226,201),(55,43,32),(83,113,73)),((248,248,248),(25,25,25),(36,115,80)),((14,26,43),(223,239,255),(109,188,255))]
 files=sorted([p for p in ROOT.rglob('*') if p.is_file() and STATE not in p.parents and p.suffix.lower()[1:] in EXT],key=lambda p:natural(str(p))); idx=0; mode='library'; book=None; page=0; zoom=1.; rotation=0; pan=[0,0]; lines=[]; cache=None; error=''; menu=0; query=''; filter_mode=0; last=pg.time.get_ticks(); reflow=False; search=''; textpos=0
 @functools.lru_cache(maxsize=32)
 def font(n):return pg.font.Font(str(Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'DejaVuSans.ttf'),n)
 def save():
  if book:
   d=saved.setdefault(str(book.p.relative_to(ROOT)),{}); d.update(page=page,reflow=reflow,zoom=zoom,rotation=rotation)
  tmp=statefile.with_suffix('.tmp'); tmp.write_text(json.dumps(saved,ensure_ascii=False)); tmp.replace(statefile)
 coverdir=STATE/'covers'; coverdir.mkdir(exist_ok=True)
 @functools.lru_cache(maxsize=20)
 def cover(path):
  p=Path(path); dest=coverdir/(hashlib.sha256((str(p)+str(p.stat().st_mtime_ns)).encode()).hexdigest()+'.jpg')
  try:
   if not dest.exists():
    b=Book(p)
    try:
     if b.text is not None:return None
     im=b.image(0,100,140,1,0,False); im.save(dest,'JPEG')
    finally:b.close()
   return pg.image.load(str(dest)).convert()
  except Exception:return None
 keyboard=list('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')+['ESPAÇO','APAGAR','OK']; ki=0
 def wrap(t):
  f=font(cfg['size']); out=[]
  for para in t.splitlines():
   line=''
   for word in para.split():
    while f.size(word)[0]>640-2*cfg['margin']:
     k=max(1,int(len(word)*(628-2*cfg['margin'])/max(1,f.size(word)[0]))); out.append(word[:k]); word=word[k:]
    candidate=(line+' '+word).strip()
    if f.size(candidate)[0]>640-2*cfg['margin']:out.append(line); line=word
    else:line=candidate
   out.append(line)
  return out or ['']
 def per():return max(1,390//(cfg['size']+cfg['spacing']))
 def total():return max(1,(len(lines)+per()-1)//per()) if reflow else max(1,book.count())
 def visible():
  return [p for p in files if query.casefold() in p.name.casefold() and (filter_mode==0 or (filter_mode==1 and saved.get(str(p.relative_to(ROOT)),{}).get('favorite')) or (filter_mode==2 and str(p.relative_to(ROOT)) in saved))]
 def openbook(p):
  nonlocal book,page,zoom,rotation,pan,lines,reflow,mode,cache,error
  if book:save(); book.close(); book=None
  try:
   book=Book(p); d=saved.setdefault(str(p.relative_to(ROOT)),{}); reflow=book.text is not None or (d.get('reflow',False) and book.doc is not None); lines=wrap(book.extract()) if reflow else []; page=min(max(0,d.get('page',0)),total()-1); zoom=d.get('zoom',1.); rotation=d.get('rotation',0); pan=[0,0]; cache=None; mode='read'; error=''; d['last_open']=time.time(); save()
  except Exception as e:error=str(e); mode='library'
 def turn(n):
  nonlocal page,cache,pan,last
  page=max(0,min(total()-1,page+n)); cache=None; pan=[0,0]; last=pg.time.get_ticks(); save()
 def label(t,x,y,n=20,c=None):screen.blit(font(n).render(str(t),True,c or themes[cfg['theme']][1]),(x,y))
 running=True; tick=pg.time.get_ticks(); accumulated=0
 while running:
  bg,fg,accent=themes[cfg['theme']]; screen.fill(bg); now=pg.time.get_ticks()
  if mode=='read' and book:
   accumulated+=min(1000,now-tick)
   if accumulated>=10000:
    d=saved.setdefault(str(book.p.relative_to(ROOT)),{}); d['seconds']=d.get('seconds',0)+accumulated/1000; accumulated=0; save()
  tick=now
  if mode=='read' and cfg['auto'] and now-last>cfg['auto']*1000:turn(1)
  for ev in pg.event.get():
   if ev.type==pg.QUIT:running=False; continue
   key=None
   if ev.type==pg.KEYDOWN:key=ev.key
   elif ev.type==pg.JOYBUTTONDOWN:key={0:pg.K_RETURN,1:pg.K_ESCAPE,2:pg.K_x,3:pg.K_y,4:pg.K_q,5:pg.K_e,6:pg.K_TAB,7:pg.K_F1,8:pg.K_l,9:pg.K_r,10:pg.K_MINUS,11:pg.K_EQUALS}.get(ev.button)
   elif ev.type==pg.JOYHATMOTION:key=pg.K_UP if ev.value[1]>0 else pg.K_DOWN if ev.value[1]<0 else pg.K_LEFT if ev.value[0]<0 else pg.K_RIGHT if ev.value[0]>0 else None
   elif ev.type==pg.JOYAXISMOTION and abs(ev.value)>.7 and ev.axis in (0,1):key=(pg.K_LEFT if ev.value<0 else pg.K_RIGHT) if ev.axis==0 else (pg.K_UP if ev.value<0 else pg.K_DOWN)
   if key is None:continue
   if mode in ('search','find'):
    if key in (pg.K_LEFT,pg.K_RIGHT,pg.K_UP,pg.K_DOWN):
     ki=(ki+{pg.K_LEFT:-1,pg.K_RIGHT:1,pg.K_UP:-8,pg.K_DOWN:8}[key])%len(keyboard); continue
    if key==pg.K_RETURN and ev.type!=pg.KEYDOWN and keyboard[ki]!='OK':
     k=keyboard[ki]; value=query if mode=='search' else search; value=value[:-1] if k=='APAGAR' else value+(' ' if k=='ESPAÇO' else k)
     if mode=='search':query=value
     else:search=value
     continue
    if key==pg.K_ESCAPE:mode='library' if mode=='search' else 'read'
    elif key==pg.K_RETURN:
     if mode=='find' and book:
      if reflow:
       hit=next((i for i,s in enumerate(lines) if search.casefold() in s.casefold()),None)
       if hit is not None:page=hit//per(); cache=None; save()
      elif book.doc:
       hit=next((i for i,p in enumerate(book.doc) if search.casefold() in p.get_text().casefold()),None)
       if hit is not None:page=hit; cache=None; save()
     mode='library' if mode=='search' else 'read'; idx=0
    elif key==pg.K_BACKSPACE:
     if mode=='search':query=query[:-1]
     else:search=search[:-1]
    elif ev.type==pg.KEYDOWN and ev.unicode.isprintable():
     if mode=='search':query+=ev.unicode
     else:search+=ev.unicode
    continue
   if mode=='library':
    v=visible(); idx=min(idx,max(0,len(v)-1))
    if key==pg.K_ESCAPE:running=False
    elif key==pg.K_UP:idx=max(0,idx-1)
    elif key==pg.K_DOWN:idx=min(max(0,len(v)-1),idx+1)
    elif key==pg.K_RETURN and v:openbook(v[idx])
    elif key==pg.K_x and v:
     d=saved.setdefault(str(v[idx].relative_to(ROOT)),{}); d['favorite']=not d.get('favorite',False); save()
    elif key==pg.K_y:filter_mode=(filter_mode+1)%3; idx=0
    elif key==pg.K_TAB:mode='search'; ki=0
    elif key==pg.K_F1:mode='settings'; menu=0
   elif mode=='read':
    if key in (pg.K_ESCAPE,pg.K_l):save(); mode='library'; book.close(); book=None
    elif key in (pg.K_q,pg.K_e):turn((1 if key==pg.K_e else -1)*(-1 if cfg['manga'] else 1))
    elif key==pg.K_x:cfg['theme']=(cfg['theme']+1)%len(themes); save()
    elif key==pg.K_y:rotation=(rotation+90)%360; cache=None; save()
    elif key in (pg.K_MINUS,pg.K_EQUALS):zoom=max(1,min(4,zoom+(.25 if key==pg.K_EQUALS else -.25))); cache=None; save()
    elif key in (pg.K_LEFT,pg.K_RIGHT,pg.K_UP,pg.K_DOWN):
     if reflow:turn(1 if key in (pg.K_DOWN,pg.K_RIGHT) else -1)
     else:pan[0]+=40 if key==pg.K_LEFT else -40 if key==pg.K_RIGHT else 0; pan[1]+=40 if key==pg.K_UP else -40 if key==pg.K_DOWN else 0
    elif key==pg.K_r:
     d=saved.setdefault(str(book.p.relative_to(ROOT)),{}); marks=d.setdefault('marks',[]); marks.remove(page) if page in marks else marks.append(page); save()
    elif key==pg.K_TAB:mode='contents'; menu=0
    elif key==pg.K_F1:mode='settings'; menu=0
   elif mode=='contents':
    marks=saved.get(str(book.p.relative_to(ROOT)),{}).get('marks',[]); entries=[('Marcador '+str(p+1),p) for p in marks]+([(x[1],x[2]-1) for x in book.doc.get_toc()] if book.doc and not reflow else [])
    if key==pg.K_ESCAPE:mode='read'
    elif key==pg.K_UP:menu=max(0,menu-1)
    elif key==pg.K_DOWN:menu=min(max(0,len(entries)-1),menu+1)
    elif key==pg.K_RETURN and entries:page=max(0,min(total()-1,entries[menu][1])); cache=None; mode='read'; save()
   elif mode=='settings':
    if key==pg.K_ESCAPE:mode='read' if book else 'library'
    elif key==pg.K_UP:menu=(menu-1)%11
    elif key==pg.K_DOWN:menu=(menu+1)%11
    elif key in (pg.K_RETURN,pg.K_LEFT,pg.K_RIGHT):
     if menu==0:cfg['theme']=(cfg['theme']+1)%4
     elif menu==1:
      cfg['size']=18 if cfg['size']>=34 else cfg['size']+2
      if reflow and book:lines=wrap(book.extract()); page=min(page,total()-1)
     elif menu==2:cfg['manga']=not cfg['manga']
     elif menu==3:cfg['auto']={0:10,10:20,20:30,30:0}[cfg['auto']]
     elif menu==4:cfg['crop']=not cfg['crop']; cache=None
     elif menu==5 and book and book.doc:
      reflow=not reflow; lines=wrap(book.extract()) if reflow else []; page=0; cache=None
     elif menu==6 and book:mode='find'; search=''; ki=0
     elif menu==7:cfg['brightness']=100 if cfg['brightness']<=25 else cfg['brightness']-25
     elif menu==8:cfg['spacing']=3 if cfg['spacing']>=11 else cfg['spacing']+2
     elif menu==9:cfg['margin']=16 if cfg['margin']>=40 else cfg['margin']+8
     elif menu==10:cfg['covers']=not cfg['covers']
     if menu in (8,9) and reflow and book:lines=wrap(book.extract()); page=min(page,total()-1)
     save()
  label('DeepReader 1.1',16,10,24,accent)
  if mode=='library':
   v=visible(); label(['Todos','Favoritos','Histórico'][filter_mode]+'  •  '+str(len(v))+' arquivos',16,45,18)
   start=max(0,idx-3)
   for j,p in enumerate(v[start:start+5],start):
    y=78+(j-start)*67
    if j==idx:pg.draw.rect(screen,accent,(10,y-3,620,64),2,border_radius=5)
    d=saved.get(str(p.relative_to(ROOT)),{}); im=cover(str(p)) if cfg['covers'] else None
    if im:screen.blit(pg.transform.smoothscale(im,(42,56)),(20,y))
    label(('★ ' if d.get('favorite') else '')+p.stem[:40],72,y,19); label(p.suffix.upper()[1:]+'  |  '+str(int(d.get('seconds',0)//60))+' min  |  pág. '+str(d.get('page',0)+1),72,y+27,15,accent)
   if not v:label('Copie seus livros para EASYROMS/books',20,120,20)
   if error:label(error[:70],12,425,16,(230,100,100))
   label('A Abrir   X Favorito   Y Filtro   START Ajustes',12,454,16)
  elif mode=='read':
   try:
    if reflow:
     for j,s in enumerate(lines[page*per():(page+1)*per()]):label(s,cfg['margin'],49+j*(cfg['size']+cfg['spacing']),cfg['size'])
    else:
     if cache is None:
      im=book.image(page,620,390,zoom,rotation,cfg['crop']); cache=pg.image.fromstring(im.tobytes(),im.size,'RGB')
     screen.set_clip(pg.Rect(0,44,640,394)); screen.blit(cache,((640-cache.get_width())//2+pan[0],44+(394-cache.get_height())//2+pan[1])); screen.set_clip(None)
   except Exception as e:label(str(e)[:65],12,100,18)
   pg.draw.rect(screen,accent,(12,440,int(616*(page+1)/total()),3)); label(f'L1/R1 Página {page+1}/{total()}   B Biblioteca',12,452,17)
  elif mode=='settings':
   opts=[f'Tema: {cfg["theme"]+1}/4',f'Fonte: {cfg["size"]}',f'Mangá: {cfg["manga"]}',f'Página automática: {cfg["auto"]}s',f'Recortar PDF: {cfg["crop"]}',f'Texto adaptado: {reflow}','Buscar no livro',f'Brilho visual: {cfg["brightness"]}%',f'Espaçamento: {cfg["spacing"]}',f'Margens: {cfg["margin"]}',f'Capas: {cfg["covers"]}']
   for i,s in enumerate(opts):label(('> ' if i==menu else '  ')+s,20,55+i*35,20,accent if i==menu else fg)
  elif mode=='contents':
   entries=[('Marcador '+str(p+1),p) for p in saved.get(str(book.p.relative_to(ROOT)),{}).get('marks',[])]+([(x[1],x[2]-1) for x in book.doc.get_toc()] if book.doc and not reflow else [])
   for i,(s,p) in enumerate(entries[max(0,menu-7):max(0,menu-7)+10],max(0,menu-7)):label(('> ' if i==menu else '')+s[:55],20,60+(i-max(0,menu-7))*36,20)
  else:
   label('Busca • direcional + A / teclado USB',20,65); label((query if mode=='search' else search)[-45:],20,105)
   for i,k in enumerate(keyboard):
    x=12+(i%8)*78; y=155+(i//8)*49
    pg.draw.rect(screen,accent if i==ki else fg,(x,y,74,43),2); label(k,x+4,y+12,14)
  if cfg['brightness']<100:
   shade=pg.Surface((640,480)); shade.fill((0,0,0)); shade.set_alpha(int(255*(100-cfg['brightness'])/100)); screen.blit(shade,(0,0))
  pg.display.flip(); clock.tick(15)
 save()
 if book:book.close()
 pg.quit()
if __name__=='__main__':main()
