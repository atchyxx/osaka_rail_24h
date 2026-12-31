# 全国鉄道運行本数データ2026（西澤明、CC BY 4.0）から、大阪・京都の路線・駅と推定ダイヤを作る   python3 -I kansai.py <取得データ> <府県フォルダー> <config.json>
#   事実＝路線の形・駅の位置・区間ごとの平日の本数・駅ごとの停車本数。仮定＝時刻（朝夕を多めにした配分）・速さ・どの列車がどこに停まるか。特急など有料列車は元データに入っていない。実際の時刻表ではない
import json,sys,csv,re,math,collections,os
SRC,OUT,CFG=sys.argv[1:4];C=json.load(open(CFG,encoding='utf8'));b=json.load(open(OUT+'/box.json'))
E=collections.defaultdict(list)
for r in list(csv.reader(open(SRC+'/unkohonsu2026_rosen_eki_sjis.csv',encoding='cp932')))[1:]:E[r[1],r[3]].append(r)
KU=collections.defaultdict(list)
for r in list(csv.reader(open(SRC+'/unkohonsu2026_rosen_kukan_sjis.csv',encoding='cp932')))[1:]:KU[r[1],r[3]].append(r)
G=collections.defaultdict(list)
for f in json.load(open(SRC+'/unkohonsu2026_rosen_kukan.geojson',encoding='utf8'))['features']:
    p=f['properties'];G[str(p['事業者コード']),str(p['路線コード'])].append((p['区間コード'],f['geometry']['coordinates']))
km=lambda a,c:math.hypot((a[0]-c[0])*math.cos(math.radians(35))*111.32,(a[1]-c[1])*110.97)
W=[(5,.35),(6,.8),(7,1.6),(8,1.6),(9,1.1),(10,.9),(16,1.05),(17,1.35),(19,1.2),(20,1.),(22,.75),(23,.55),(24.2,0)]   # 時間帯ごとの本数の重み（仮定）
CU=[0.]
for (a,w),(c,_) in zip(W,W[1:]):CU.append(CU[-1]+w*(c-a))
def Q(u):                                             # 0〜1 → 時刻（分）
    x=u*CU[-1]
    for i in range(len(W)-1):
        if x<=CU[i+1]:return (W[i][0]+(x-CU[i])/W[i][1])*60
    return W[-1][0]*60
spread=lambda n,k:[int((i+.5)*n/k) for i in range(k)]
hm=lambda m:'%02d:%02d'%(int(m)//60%24,int(m)%60)
RW=[];CO=[];ST=[];TT=[]
for code,(name,color,op,cars) in C['kansai'].items():
    k=tuple(code.split('-'));R=E[k];inb=[i for i,r in enumerate(R) if b[0]<=float(r[8])<=b[2] and b[1]<=float(r[7])<=b[3]]
    i0,i1=max(0,inb[0]-1),min(len(R)-1,inb[-1]+1);S=R[i0:i1+1];rid=f'{op}.{code}';ids=[f'{rid}.{i}' for i in range(len(S))];pt=[(float(r[8]),float(r[7])) for r in S]
    P=[]
    for _,g in sorted(G[k]):                          # 区間をつなぐ。向きが逆なら返す
        g=[tuple(q[:2]) for q in g]
        if P and km(P[-1],g[-1])<km(P[-1],g[0]):g=g[::-1]
        elif not P and len(G[k])>1:
            n=sorted(G[k])[1][1]
            if min(km(g[0],n[0]),km(g[0],n[-1]))<min(km(g[-1],n[0]),km(g[-1],n[-1])):g=g[::-1]
        P+=g[1:] if P and km(P[-1],g[0])<.001 else g
    if km(P[0],(float(R[0][8]),float(R[0][7])))>km(P[-1],(float(R[0][8]),float(R[0][7]))):P=P[::-1]
    gap=max((km(a,c),a) for a,c in zip(P,P[1:]))[0]
    d=[0]
    for a,c in zip(pt,pt[1:]):d.append(d[-1]+km(a,c)*1.04)
    v,pen=C.get('speed',{}).get(code) or C['cruise'][op];T=[]                 # 走る速さ(km/h)と、1駅停まるごとに余分にかかる時間(分)（仮定）
    nm=[r[6] for r in R];FL=[[0]*(len(R)-1) for _ in(0,1)];pos=0
    for f in sorted(KU[k],key=lambda f:int(f[5])):                          # 区間ごとの本数を、駅と駅の間に割り当てる
        a=nm.index(f[6],pos) if f[6] in nm[pos:] else pos;e=nm.index(f[7],a+1);pos=e
        for q in range(a,e):FL[0][q]=int(f[10] or 0);FL[1][q]=int(f[11] or 0)
    bad=0
    for di in(0,1):
        J=list(range(len(S)));dep=11 if di==0 else 14;arr=10 if di==0 else 13;fl=FL[di][i0:i1];D=[d[y]-d[x] for x,y in zip(J,J[1:])]
        if di:J=J[::-1];fl=fl[::-1];D=D[::-1]
        act=[];g=0                                    # 列車 = [いまの時刻, 速達の順位, 停車駅の記録]
        for z,j in enumerate(J):
            a=len(act);e=fl[z] if z<len(fl) else 0;st=max(int(S[j][arr] or 0),int(S[j][dep] or 0));act.sort(key=lambda t:t[0])
            for t in act:
                t[0]+=D[z-1]/v*60
            n=0 if z in(0,len(J)-1) else min(a,int(S[j][arr] or 0))         # この駅に停まる本数（実データ）
            if z==len(J)-1:n=a
            order=sorted(act,key=lambda t:t[1]);halt=order[:n]
            for t in halt:t[0]+=pen;t[2].append((j,t[0]))
            if a>e:                                   # ここで終わる列車を、停まる列車から1日にまんべんなく選ぶ
                h=sorted(halt,key=lambda t:t[0]);q=a-e
                if len(h)<q:h=sorted(act,key=lambda t:t[0]);bad+=1
                out=[h[i] for i in spread(len(h),q)];o=set(map(id,out))
                for t in out:
                    if t[2][-1][0]!=j:t[2].append((j,t[0]))
                    T.append((di,t[2]))
                act=[t for t in act if id(t) not in o]
            elif a<e:
                q=e-a
                for i in range(q):g+=1;x=Q((i+(.5 if z==0 else .27))/q);act.append([x,g*.6180339887%1,[(j,x)]])
    for n,(di,h) in enumerate(T):
        if len(h)<2:continue
        TT.append(dict(id=f'{rid}.e{n}.Weekday',r=rid,tt=[{'s':ids[j],('a' if q==len(h)-1 else 'd'):hm(t)} for q,(j,t) in enumerate(h)]))
    for i,(x,r) in enumerate(zip(ids,S)):ST.append(dict(id=x,title=dict(ja=re.sub(r'[（(].*?[)）]','',r[6])),coord=list(pt[i]),railway=rid))
    RW.append(dict(id=rid,title=dict(ja=name),stations=ids,color=color,carComposition=cars));CO.append(dict(id=rid,sublines=[dict(type='main',coords=P)]))
    c=collections.Counter(j for _,h in T for j,_ in h[:-1]);w=[int(r[11] or 0)+int(r[14] or 0) for r in S];df=[abs(c[j]-w[j]) for j in range(1,len(S)-1)]
    r=[h[-1][1]-h[0][1] for _,h in T if {h[0][0],h[-1][0]}=={0,len(S)-1}]
    print(name,'駅',len(S),'列車',len(T),'区間の最多',max(FL[0][i0:i1]),max(FL[1][i0:i1]),'停車本数のずれ 平均',round(sum(df)/max(1,len(df)),1),'最大',max(df or [0]),'全線',f'{round(d[-1],1)}km',(round(min(r)),round(max(r))) if r else '-', '!!無理' if bad else '')
os.makedirs(OUT+'/tt',exist_ok=True)
json.dump(RW,open(OUT+'/railways.json','w'),ensure_ascii=False);json.dump(dict(railways=CO),open(OUT+'/coordinates.json','w'));json.dump(ST,open(OUT+'/stations.json','w'),ensure_ascii=False)
for r in RW:json.dump([t for t in TT if t['r']==r['id']],open(f"{OUT}/tt/{r['id']}.json",'w'))
print('列車',len(TT))
