"""python3 grafico.py datos.json salida.jpg -> barras de Majadahonda 2026 vs 2023"""
import json, sys
from PIL import Image, ImageDraw, ImageFont
F='/home/claude/enpapel29n/noticias/fuentes/'
S=2; W,H=1200*S,675*S
GREEN=(17,81,42); INK=(21,26,43); INK2=(74,80,104); GRID=(230,232,238); OLD=(190,196,210)
COL={'PP':(5,86,161),'PSOE':(225,19,24),'VOX':(30,193,24),'FA':(230,80,120),'D21':(120,120,140),'SALF':(110,90,60)}
NOM={'VOX':'Vox','FA':'Frente Amplio','D21':'Democracia21'}
f=lambda n,s: ImageFont.truetype(F+n,s*S)
d=json.load(open(sys.argv[1])); m=next(x for x in d['nw'] if x['n']=='MAJADAHONDA')
ps=m['ps'][:5]
im=Image.new('RGB',(W,H),'white'); dr=ImageDraw.Draw(im)
dr.rectangle([0,0,W,8*S],fill=GREEN); dr.rectangle([0,H-42*S,W,H],fill=GREEN)
c=lambda x:f'{x:.1f}'.replace('.',',')
dr.text((56*S,32*S),'29N · MAJADAHONDA',font=f('InterDisplay-ExtraBold.otf',22),fill=GREEN)
dr.text((56*S,58*S),'Así vota Majadahonda',font=f('InterDisplay-Black.otf',40),fill=INK)
dr.text((56*S,112*S),f'Porcentaje de voto al Congreso con el {c(m["esc"])} % escrutado. En gris, 2023',font=f('Inter-Medium.otf',20),fill=INK2)
dr.text((56*S,H-31*S),'enpapel.es · Fuente: Ministerio del Interior (resultados provisionales)',font=f('Inter-Medium.otf',17),fill='white')
n=len(ps); x0=110*S; x1=W-80*S; base=H-110*S; top=190*S; mx=max(max(p[1],p[3] or 0) for p in ps)*1.15
slot=(x1-x0)/n; bw=slot*0.32
for i,p in enumerate(ps):
    cx=x0+slot*i+slot/2
    for k,(v,col) in enumerate([(p[3],OLD),(p[1],COL.get(p[0],(100,100,100)))]):
        if v is None: continue
        bx=cx-bw-4*S if k==0 else cx+4*S
        y=base-(base-top)*v/mx
        dr.rectangle([bx,y,bx+bw,base],fill=col)
        t=c(v)+' %'; fo=f('Inter-Bold.otf' if k else 'Inter-SemiBold.otf',18 if k else 15)
        dr.text((bx+bw/2-dr.textlength(t,font=fo)/2,y-26*S),t,font=fo,fill=INK if k else INK2)
    nm=NOM.get(p[0],p[0]); fo=f('Inter-Bold.otf',19)
    dr.text((cx-dr.textlength(nm,font=fo)/2,base+12*S),nm,font=fo,fill=INK)
dr.line([x0,base,x1,base],fill=GRID,width=2*S)
im.resize((1200,675),Image.LANCZOS).save(sys.argv[2],quality=90)
print('ok')
