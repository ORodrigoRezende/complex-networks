import ast,re,json,unicodedata,difflib,collections
import networkx as nx
from paths import ENTRADA, PROCESSADOS

txt=open(ENTRADA/'linhas.txt',encoding='utf-8').read()
linhas=ast.literal_eval('{'+txt.strip().rstrip(',')+'}')
G=nx.read_graphml(ENTRADA/'sao_joao_del_rei.graphml')
def sem_acento(s): return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
def chave(s): return re.sub(r'[^a-z0-9 ]','',sem_acento(s)).strip()
ABREV={'av.':'Avenida','r.':'Rua','rua':'Rua','tv.':'Travessa','rod.':'Rodovia','dr.':'Doutor','eng.':'Engenheiro','gen.':'General','sra.':'Senhora','visc.':'Visconde','pç.':'Praça','c.':'Córrego','min.':'Ministro','ver.':'Vereador','profa.':'Professora','pref.':'Prefeito'}
ruas={}
for u,v,d in G.edges(data=True):
    n=d.get('name')
    if n:
        nomes=ast.literal_eval(n) if n.startswith('[') else [n]
        for nm in nomes:
            ruas[chave(nm)]=nm
ALIASES_RUA={
    'rua antonio francisco goncalves':'Rua Vereador Antônio F. Gonçalves',
    'rua antonio floriano':'Rua Antônio Floriano da Silva',
    'rua escrivao farnese':'Rua Escrivão Farense Silva',
    'rua jorn beline dos santos':'Rua Jornalista José Beline dos Santos',
    'rua nina barbosa neves':'Rua Nina Lobosque Neves',
    'avenida vicente rosa':'Avenida Vicente Rosa',
    'avenida oito de dezembro':'Avenida 8 de Dezembro',
    'rua bg':'Rua B G',
    'rua bn':'Rua B N',
    'rua antonio abreu':'Rua Antônio de Abreu',
    'rua andradas':'Rua dos Andradas',
}
def sem_tipo(k):
    return re.sub(r'^(rua|avenida|travessa|rodovia|praca)\s+','',k)
ruas_sem_tipo={}
for k,v in ruas.items():
    ruas_sem_tipo.setdefault(sem_tipo(k),[]).append(v)
def expande(r):
    return ' '.join(ABREV.get(w.lower(),w) for w in r.split())
def canon_rua(r):
    e=expande(r); k=chave(e)
    if k in ALIASES_RUA:
        alvo=ALIASES_RUA[k]
        if chave(alvo) in ruas: return ruas[chave(alvo)],True
        return alvo,False
    if k in ruas: return ruas[k],True
    corpo=sem_tipo(k)
    if len(corpo)>=6:
        c=difflib.get_close_matches(corpo,list(ruas_sem_tipo),1,0.85)
        if c: return ruas_sem_tipo[c[0]][0],True
    return e.replace('Sao ','São '),False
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
 'Rodoviária':None,
 'Rodoviária (volta Leite de Castro)':None,
 'Rodoviária (sentido Matosinhos)':None,
 'Terminal Rodoviário':'Rodoviária Prefeito Octávio de Almeida Neves, Rua Vereador Eli Araújo, 599',
 'HOSPITAL':None,
 'João dos Santos':'Escola Estadual João dos Santos, Avenida Leite de Castro, 1101',
 'Posto Ale':'Posto Canadá, Avenida Trinta e Um de Março, 30',
 'C. Independente':'Independente Esporte Clube, Avenida dos Independentes',
}
def canon_na_linha(seq, i):
    c=mapa[seq[i]]['canonico']
    if c=='Rodoviária':
        prox=mapa[seq[i+1]]['canonico'] if i+1<len(seq) else ''
        if 'Agostini' in prox or 'Kleber Vasques' in prox:
            return 'Rodoviária (sentido Matosinhos)'
        return 'Rodoviária (volta Leite de Castro)'
    return c
lin_norm={n:[canon_na_linha(seq,i) for i in range(len(seq))] for n,seq in linhas.items()}
for rot_rod in ('Rodoviária (volta Leite de Castro)','Rodoviária (sentido Matosinhos)'):
    if any(rot_rod in sq for sq in lin_norm.values()):
        mapa[rot_rod]={'tipo':'nomeado','canonico':rot_rod}
if not any('Rodoviária'==p for sq in lin_norm.values() for p in sq):
    mapa.pop('Rodoviária',None)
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
