import ast,re,json,unicodedata,difflib,collections
import networkx as nx
from paths import ENTRADA, PROCESSADOS

txt=open(ENTRADA/'linhas.txt',encoding='utf-8').read()
linhas=ast.literal_eval('{'+txt.strip().rstrip(',')+'}')
G=nx.read_graphml(ENTRADA/'sao_joao_del_rei.graphml')
def sem_acento(s): return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
def chave(s): return re.sub(r'[^a-z0-9 ]','',sem_acento(s)).strip()
ABREV={'av.':'Avenida','r.':'Rua','rua':'Rua','tv.':'Travessa','rod.':'Rodovia','dr.':'Doutor','eng.':'Engenheiro','gen.':'General','sra.':'Senhora','visc.':'Visconde','pç.':'Praça','c.':'Córrego'}
ruas={}
for u,v,d in G.edges(data=True):
    n=d.get('name')
    if n:
        if n.startswith('['): n=ast.literal_eval(n)[0]
        ruas[chave(n)]=n
def expande(r):
    return ' '.join(ABREV.get(w.lower(),w) for w in r.split())
def canon_rua(r):
    e=expande(r); k=chave(e)
    if k in ruas: return ruas[k],True
    c=difflib.get_close_matches(k,list(ruas),1,0.85)
    return (ruas[c[0]],True) if c else (e.replace('Sao ','São '),False)
mapa={}
for p in sorted({p for l in linhas.values() for p in l}):
    m=re.match(r'^((?:Avenida|Av|Rua|R|Travessa|Tv|Rodovia|Rod)\.?\s.+?)[,\s]+(\d+[A-Za-z]?)$',p.strip())
    if m or re.match(r'^(Avenida|Av|Rua|R|Travessa|Tv|Rodovia|Rod)\b\.?\s',p):
        if m: rua,num=m.group(1),m.group(2)
        else: rua,num=re.sub(r',?\s*$','',p),None
        rua=re.sub(r',?\s*BR\s*265','',rua).rstrip(', ')
        cr,ok=canon_rua(rua)
        mapa[p]={'tipo':'endereco','rua':cr,'numero':num,'rua_no_grafo':ok,'canonico':f'{cr}, {num}' if num else cr}
    else:
        mapa[p]={'tipo':'nomeado','canonico':re.sub(r'\s+',' ',p).strip()}
# duplicatas
g=collections.defaultdict(list)
for p,v in mapa.items(): g[chave(v['canonico'])].append(p)
dups={k:v for k,v in g.items() if len(v)>1}
print('duplicatas:',dups)
print('enderecos',sum(v['tipo']=='endereco' for v in mapa.values()),'nomeados',sum(v['tipo']=='nomeado' for v in mapa.values()))
print('ruas fora do grafo:',sorted({v['rua'] for v in mapa.values() if v['tipo']=='endereco' and not v['rua_no_grafo']}))
print([p for p,v in mapa.items() if v['tipo']=='nomeado'])
json.dump(mapa,open(PROCESSADOS/'mapa_paradas.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)

# ---------- saídas ----------
import csv
# consultas melhores para pontos nomeados, achadas por pesquisa na web (conferir!)
CONSULTA={
 'Santa Casa':'Santa Casa de Misericórdia, Avenida Tiradentes',
 'Campus CTAN':'UFSJ Campus Tancredo Neves, BR-494, km 2',
 'UNIPTAN':'UNIPTAN, São João del-Rei',
 'Rodoviária':None,  # fontes divergem (ver relatório); resolver pela vizinhança na linha
 'Terminal Rodoviário':'Rodoviária Prefeito Octávio de Almeida Neves, Rua Vereador Eli Araújo, 599',
 'HOSPITAL':None,
}
lin_norm={n:[mapa[p]['canonico'] for p in seq] for n,seq in linhas.items()}
json.dump(lin_norm,open(PROCESSADOS/'linhas_normalizadas.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
vistos={}
for p,v in mapa.items():
    k=chave(v['canonico']); vistos.setdefault(k,v['canonico'])
with open(PROCESSADOS/'paradas.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['canonico','tipo','consulta_geocoder','rua_no_grafo'])
    for k,c in sorted(vistos.items(),key=lambda x:x[1]):
        v=next(v for v in mapa.values() if chave(v['canonico'])==k)
        if v['tipo']=='endereco': q=f"{c}, São João del-Rei, MG, Brasil"
        else:
            q=CONSULTA.get(c,f"{re.sub(r'\\(.*?\\)','',c).strip()}")
            q=f"{q}, São João del-Rei, MG, Brasil" if q else ''
        w.writerow([c,v['tipo'],q,v.get('rua_no_grafo','')])
print(len(vistos),'paradas únicas após normalizar')
