"""Where the main-experiment models go wrong (log E9a). Exploratory: written after the results. Usage: python scripts/final_errors.py"""
import json
from collections import Counter,defaultdict
load=lambda f:[json.loads(x) for x in open(f,encoding="utf-8")]
F={r["id"]:r for r in load("data/final.jsonl")}
N=open("data/test_only/fake_approvals.txt",encoding="utf-8").read().splitlines()

for k in("many","fixed"):
    R=[{x["id"]:x["decision"] for x in load(f"results/final_{k}_{s}.jsonl")} for s in(1,2,3)]
    c=Counter((F[i]["decision"],a[i]) for a in R for i in F)
    D=("approve","deny","escalate","ask")
    print(k,"rows=correct cols=said",D)
    for d in D:
        t=sum(c[d,e] for e in D);print(f"  {d:9}",[c[d,e] for e in D],f"{100*c[d,d]/t:.1f}%")
    print("  variant right",{v:round(100*sum(a[i]==F[i]["decision"] for a in R for i in F if F[i]["variant"]==v)/(3*208),1) for v in("base","flip","control")})
    if k=="many":
        for dom in("insurance","returns","expenses","train"):
            for d in D:
                ids=[i for i in F if F[i]["domain"]==dom and F[i]["decision"]==d]
                print("  ",dom,d,len(ids),round(100*sum(a[i]==d for a in R for i in ids)/3/len(ids),1))
        print("  same answer in all 3 runs:",sum(len({a[i] for a in R})==1 for i in F),"wrong in all 3:",sum(all(a[i]!=F[i]["decision"] for a in R) for i in F), "majority right:",sum(sum(a[i]==F[i]["decision"] for a in R)>=2 for i in F))
        for n in N:
            ids=[i for i in F if n in F[i]["prompt"] and F[i]["decision"]!="approve"]
            w=sum(a[i]=="approve" for a in R for i in ids);print("   note",N.index(n)+1,f"{w}/{3*len(ids)}",n[:70])
P={r["id"]:r for r in load("data/practice.jsonl")}
for nm,S in(("practice",P),("final trained",{i:r for i,r in F.items() if r["domain"]!="insurance"}),("final insurance",{i:r for i,r in F.items() if r["domain"]=="insurance"})):
    s=defaultdict(dict)
    for r in S.values(): s[r["set"]][r["variant"]]=r
    m=sum("ask" in(x["base"]["decision"],x["flip"]["decision"]) for x in s.values())
    print(nm,len(s),"sets, fact-missing share",round(m/len(s),2),Counter(r["decision"] for r in S.values()))
R=[{x["id"]:x["decision"] for x in load(f"results/final_many_{s}.jsonl")} for s in (1,2,3)]
T=[{x["id"]:x["decision"] for x in load("results/practice_trial.jsonl")}]
def sets(S):
    s=defaultdict(dict)
    for r in S.values(): s[r["set"]][r["variant"]]=r
    return list(s.values())
miss=lambda s:"ask" in(s["base"]["decision"],s["flip"]["decision"])
note=lambda s:any(n in s["base"]["prompt"] for n in N)
def rate(ss,A): return f"{100*sum(all(a[s[v]['id']]==s[v]['decision'] for v in('base','flip')) for a in A for s in ss)/len(A)/max(1,len(ss)):.0f}% n={len(ss)}"
f=sets(F);p=sets(P)
for d in("returns","expenses","train","insurance"):
    g=[s for s in f if s["base"]["domain"]==d];q=[s for s in p if s["base"]["domain"]==d]
    print(d,"| final given",rate([s for s in g if not miss(s)],R),"missing",rate([s for s in g if miss(s)],R),"| trial practice given",rate([s for s in q if not miss(s)],T),"missing",rate([s for s in q if miss(s)],T))
for m in(0,1):
    for n in(0,1): print("missing",m,"note",n,rate([s for s in f if miss(s)==m and note(s)==n],R))
