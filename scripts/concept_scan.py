import sqlite3,re,glob,os,collections,sys
con=sqlite3.connect('database/data/novel2anima.db'); con.row_factory=sqlite3.Row
def norm(x): return re.sub(r'\s+',' ',re.sub(r'\\(|\\)','',x.strip().lower().replace('_',' ')))
terms={}
for r in con.execute("select concept_id,term from concept_terms"): terms.setdefault(norm(r['term']),set()).add(r['concept_id'])
concepts={r['id']:dict(r) for r in con.execute("select * from concepts")}
rules=collections.defaultdict(list)
for r in con.execute("select * from concept_rules"): rules[r['concept_id']].append(dict(r))
albums=[a for a in sys.argv[1:]] or ['plaza_free_use_mob']
for alb in albums:
    agg=collections.Counter(); ex=collections.defaultdict(list)
    for f in sorted(glob.glob(f'sources/{alb}/shots/*.prompt.txt')):
        k=os.path.basename(f).split('.')[0]
        tags=[norm(t) for t in open(f,encoding='utf-8').read().splitlines()[0].split(',') if t.strip()]
        present={}
        for t in tags:
            for cid in terms.get(t,()): present.setdefault(cid,set()).add(t)
        probs=set(); groups=collections.defaultdict(list)
        for cid in present:
            if concepts[cid]['mutex_group']: groups[concepts[cid]['mutex_group']].append(concepts[cid]['key'])
        for g,ks in groups.items():
            if len(ks)>1: probs.add('MUTEX:'+g+':'+'+'.join(sorted(set(ks))))
        for cid in present:
            for r in rules.get(cid,[]):
                rel=r['relation']; tk=r['target_ref']; ck=concepts[cid]['key']
                if rel=='SUGGESTS': continue
                if rel=='REQUIRES_ANY':
                    opts=[norm(x) for x in tk.split('|')]
                    if not any(o in tags for o in opts): probs.add('REQ_ANY:'+ck+':'+tk)
                elif r['target_kind']=='CONCEPT':
                    row=con.execute("select id from concepts where key=?",(tk,)).fetchone()
                    hit={row[0]}&set(present) if row else set()
                    if rel=='CONFLICTS' and hit: probs.add('CONFLICT:'+ck+':'+tk)
                    if rel in ('REQUIRES','IMPLIES') and not hit: probs.add(rel+':'+ck+':'+tk)
                elif r['target_kind']=='TAG':
                    hit=norm(tk) in tags
                    if rel=='CONFLICTS' and hit: probs.add('CONFLICT:'+ck+':tag '+tk)
                    if rel in ('REQUIRES','IMPLIES') and not hit: probs.add(rel+':'+ck+':tag '+tk)
        for p in probs: agg[p]+=1; ex[p].append(k)
    print('###',alb)
    if not agg: print('  clean')
    for p,n in agg.most_common(): print(f'  [{n}] {p}  {",".join(ex[p])[:160]}')
