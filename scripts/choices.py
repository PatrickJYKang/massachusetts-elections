"""Compare primary maps without treating candidates as fixed ideological units."""
from itertools import combinations
import numpy as np
import pandas as pd
from study import OUT,read,save,corr,share

def main():
    panel=pd.read_csv(OUT/'municipal_panel.csv')
    t=panel[panel.date=='2000-03-07'].set_index('town_id').sort_index()
    v=read('elections/returns_municipal_long')
    m=read('voteview/ma_members')
    save(m[m.bioname.str.match('MARKEY|MOULTON|LYNCH|KENNEDY, Joseph P. III')],'choices/legislative_records')
    f=pd.read_csv(OUT/'choices/fields.csv')
    f=f[(f.district=='Statewide')&f.stage.str.endswith('Democratic Primary')&(f.field5>=2)]
    values=[];summ=[];maps={};meta={};mark={}
    for eid,rows in f.groupby('election_id'):
        r=rows.iloc[0]
        u=v[v.election_id==eid]
        grid=u[u.choice_type=='candidate'].pivot(index='town_id',columns='choice',values='votes').fillna(0)
        named=grid.sum(axis=1)
        ballot=u.pivot_table(index='town_id',columns='choice_type',values='votes',aggfunc='sum')
        assert len(grid)==351 and grid.index.equals(t.index)
        if eid==136227:
            grid['Sanders + Warren']=grid['Bernie Sanders']+grid['Elizabeth A. Warren']
        for name,x in grid.items():
            s=100*x/named.replace(0,np.nan)
            k=f'{eid} {name}'
            stats=dict(election_id=eid,year=r.year,date=r.date,office=r.office,name=name,field10=r.field10,
                       special=r.stage.startswith('Special'),vote_pct=100*x.sum()/named.sum(),
                       blank_pct=100*ballot.blanks.sum()/ballot.total_votes_cast.sum())
            if name=='Edward J. Markey':mark[r.year]=(share(named).values/100,s.values)
            result=pd.DataFrame(dict(town_id=t.index,votes=x,named=named,ballots=ballot.total_votes_cast,
                                     blanks=ballot.blanks,pct=s,deviation=s-stats['vote_pct'],key=k))
            values.append(result.reset_index(drop=True))
            for col in ['ba00','mfg00','density']:
                stats['corr_'+col]=corr(s,t[col],named)
            for col,mask in [('industrial',t.industrial),('ba5',t.education==5),('ba1',t.education==1),('Boston',t.town_name=='Boston')]:
                stats[col]=100*x[mask].sum()/named[mask].sum()
            summ.append(stats)
            if stats['vote_pct']>=5:
                maps[k]=(s.values,named.values)
                meta[k]=stats
    save(pd.concat(values),'choices/town_votes')
    save(summ,'choices/candidates')
    pairs=[]
    for k,l in combinations(maps,2):
        x,a=maps[k]; y,b=maps[l]
        if meta[k]['election_id']==meta[l]['election_id']:continue
        w=np.sqrt(a*b)
        pairs.append(dict(first=k,second=l,same_ballot=meta[k]['date']==meta[l]['date'],
                          both_main=min(meta[k]['field10'],meta[l]['field10'])>=2,weighted=corr(x,y,w),
                          equal=corr(x,y,np.ones(len(x))),fixed=corr(x,y,t.adult00),without_boston=corr(x,y,w*(t.town_name!='Boston'))))
    save(pairs,'choices/pairs')
    # Use actual House general ballot fragments as indicators of exposure, never land area.
    seats={2013:(2012,8),2020:(2018,4),2026:(2024,6)}
    seats['Markey']=(2012,5)
    exposure={}
    for key,(year,district) in seats.items():
        h=v[(v.year==year)&(v.stage=='General Election')&(v.office=='U.S. House')&(v.choice_type=='total_votes_cast')]
        h=h.assign(cd=h.district.str.extract(r'^(\d+)')[0].astype(int))
        den=h.groupby('town_id').votes.sum()
        exposure[key]=(h[h.cd==district].groupby('town_id').votes.sum().reindex(t.index,fill_value=0)/den)
        assert len(den)==351 and den.min()>0
    districts=[];results=[];towns=[]
    for year,(w,s) in sorted(mark.items()):
        for d,a in exposure.items():
            for label,mask in [('inside',a==1),('outside',a==0),('split',a.between(0,1,inclusive='neither'))]:
                if mask.any():districts.append(dict(year=year,base=d,part=label,towns=mask.sum(),
                     markey=np.average(s[mask],weights=w[mask]),weight=w[mask].sum()*100))
    save(districts,'choices/districts')
    for y,z in combinations(sorted(mark),2):
        w0,p0=mark[y];w1,p1=mark[z]
        for sample,keep in [('all',t.pop00>0),('outside both challengers',(exposure[y]+exposure[z])==0),
                            ('outside candidates',(exposure[y]+exposure[z]+exposure['Markey'])==0),
                            ('outside Boston',t.town_name!='Boston')]:
            a=w0*keep.values;b=w1*keep.values
            a=a/a.sum();b=b/b.sum()
            within=(b+a)/2*(p1-p0)
            mix=(b-a)*(p1+p0)/2
            assert abs(within.sum()+mix.sum()-(b@p1-a@p0))<1e-8
            results.append(dict(start=y,end=z,sample=sample,n=keep.sum(),initial=a@p0,final=b@p1,
                change=b@p1-a@p0,fixed_initial_weights=a@p1,reverse=b@p0,composition=mix.sum(),within=within.sum(),
                corr=corr(p0,p1,np.sqrt(a*b)),gains=((p1>p0)&keep).sum()))
            if sample=='all':
                towns.append(pd.DataFrame(dict(start=y,end=z,town_id=t.index,town=t.town_name,weight0=100*a,weight1=100*b,
                    pct0=p0,pct1=p1,change=p1-p0,composition=mix,within=within,home0=exposure[y],home1=exposure[z],markey=exposure['Markey'])))
    save(results,'choices/markey')
    save(pd.concat(towns),'choices/markey_towns')

def precincts():
    # Independently matched within each year only. Require identical keys and exact municipal sums.
    panel=pd.read_csv(OUT/'municipal_panel.csv').query("series=='State' and year>=2012")
    ids=set(panel.gen_id)|{int(i) for v in panel.primary_ids.unique() for i in v.split('|')}
    f=pd.read_parquet(OUT.parent/'data/processed/elections/returns_precinct_long.parquet',filters=[('election_id','in',list(ids))])
    out=[];tot=[];by=[]
    for y,a in panel.groupby('year'):
        g=f[(f.election_id==a.gen_id.iloc[0]) & (f.party=='Democratic') & (f.choice_type=='candidate')].copy()
        p=f[f.election_id.isin(list(map(int,a.primary_ids.iloc[0].split('|')))) & (f.choice_type=='total_votes_cast')].copy()
        # A one-row municipality on both ballots is a verified whole town even when
        # its precinct is labeled "1" in September and left blank in November.
        one=p.groupby('town_id').size().eq(1) & g.groupby('town_id').size().eq(1)
        for frame in (p,g):
            frame.loc[frame.town_id.isin(one[one].index),'precinct_key']=frame.town_id.astype(str)+'||whole'
        keys=['town_id','precinct_key']
        q=pd.concat([p.groupby(keys).votes.sum().rename('p'),g.groupby(keys).votes.sum().rename('g')],axis=1)
        tab=q.groupby(level=0).sum()
        a=a.set_index('town_id')
        good=(tab.p==a.d_ballots)&(tab.g==a.d_ge)&~q.isna().any(axis=1).groupby(level=0).any()
        good &= ~pd.concat([p[p.duplicated(keys)],g[g.duplicated(keys)]]).groupby('town_id').size().reindex(good.index,fill_value=0).gt(0)
        b=q.loc[good[good].index,:].copy()
        b['primary_local']=b.p/b.groupby(level=0).p.transform('sum')*100
        b['general_local']=b.g/b.groupby(level=0).g.transform('sum')*100
        b['local_gap']=b.primary_local-b.general_local
        b['year']=y
        out.append(b.reset_index())
        u=b.local_gap.abs().groupby(level=0).sum()/2
        by.append(pd.DataFrame(dict(year=y,town_id=a.index,town=a.town_name,precincts=q.groupby(level=0).size(),
                  verified=good,within_dissimilarity=u)).reset_index(drop=True))
        P,G=share(b.p),share(b.g)
        tot.append(dict(year=y,verified_towns=good.sum(),verified_pct=a.loc[good,'P'].sum(),precincts=len(b),
                  precinct_dissimilarity=abs(P-G).sum()/2,town_dissimilarity=abs((P-G).groupby(level=0).sum()).sum()/2))
    save(pd.concat(out),'geography/precincts')
    save(pd.concat(by),'geography/within_cities')
    save(tot,'checks/precincts')
if __name__=='__main__':
    main()
    precincts()
