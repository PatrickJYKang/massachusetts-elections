"""Fixed geography, descriptive decompositions, sensitivity tests and participation regressions."""
import numpy as np
import pandas as pd
from study import share, corr, save, OUT

def read_panel():
    return pd.read_csv(OUT/'municipal_panel.csv')

def aggregates(t):
    a=t.copy()
    a['industrial_group']=np.where(a.industrial,'Industrial cities','Remaining towns')
    a['education_mfg']=a.education.astype(str)+' / '+a.manufacturing.astype(str)
    a['education_density']=a.education.astype(str)+' / '+a.density_band.astype(str)
    a['education_region']=a.education.astype(str)+' / '+a.region
    a['all_towns']='All'
    dims=['education','density_band','manufacturing','region','industrial_group','education_density','education_mfg','education_region','all_towns']
    cols=['P','G','A','gap','tilt','P_rep','G_rep','rep_gap','A_proxy','E','U','R','adult_share','pop_share','d_ballots','registered','enrolled','d_ge','r_ge','all_ge']
    key=['series','date','year','period','general']
    result=[]
    for dim in dims:
        gb=a.groupby(key+[dim])
        x=gb[cols].sum(min_count=1)
        x['towns']=gb.size()
        x['group_type']=dim
        x['local_dem2']=100*x.d_ge/(x.d_ge+x.r_ge)
        x['enrolled_pct']=100*x.enrolled/x.registered
        x['per1000']=1000*x.d_ballots/x.registered
        x['above']=x.gap>0
        result.append(x.reset_index().rename(columns={dim:'group'}))
    z=pd.concat(result,ignore_index=True)
    z['group']=z.group.astype(str)
    save(z,'geography/group_elections')
    g=z[z.series!='Senate special'].groupby(['series','period','group_type','group'])
    p=g[cols+['towns','enrolled_pct','per1000','local_dem2']].mean()
    p['n_dates']=g.size()
    p['n_with_registration']=g.R.count()
    p['above']=g.above.sum()
    save(p.reset_index(),'geography/group_periods')
    h=t[t.series=='State'].groupby(['town_id','town_name','period'])
    m=h[cols+['relative','dem2','per1000','enrollment_pct']].mean()
    m['above']=h.gap.apply(lambda x:(x>0).sum())
    save(m.reset_index(),'geography/town_periods')
    measures=[]
    for (series,date),b in t.groupby(['series','date']):
        row=dict(date=date,series=series,y=b.year.iloc[0],ballots=b.d_ballots.sum(),R_ballots=b.r_ballots.sum(),
            dissimilarity=b.gap.abs().sum()/2,rep_dissimilarity=b.rep_gap.abs().sum()/2,
            dem_vs_all=(b.P-b.A).abs().sum()/2,primary_vs_enrollment=(b.P-b.E).abs().sum(min_count=1)/2,
            d_contests=b.d_contests.iloc[0],r_contests=b.r_contests.iloc[0],
            contested_house_pct=b.P@b.d_house,registered=b.registered.sum(min_count=1),
            dem_enrolled=b.enrolled.sum(min_count=1),unenrolled=b.unenrolled.sum(min_count=1))
        for var in ['ba00','ba','mfg00','density','college00','65plus','owner','hisp','nh_black','nh_asian']:
            for weight in ['P','G','A','E','P_rep']:
                row[var+'_'+weight]=b[var]@b[weight]/100
        measures.append(row)
    save(measures,'geography/elections')
    cases=[]
    for series in ['State','Presidential']:
        a=t[t.series==series].copy()
        for sample,f in [('full',a),('no House proxy',a[~a.year.isin([2004,2016])]),('competitive statewide',a[a.d_contests>0]),
                         ('November president',a[a.general=='President']),('November governor',a[a.general=='Governor']),
                         ('no campus towns',a[~a.large_campus]),('no Boston',a[a.town_name!='Boston']),
                         ('at least 5000 residents',a[a.pop00>=5000])]+[
                         ('omit '+str(year),a[a.year!=year]) for year in sorted(a.year.unique())]+[
                         ('omit '+r,a[a.region!=r]) for r in a.region.unique()]:
            b=f[f.period!='middle'].copy()
            if b.period.nunique()!=2:continue
            for group,mask in [('BA5',b.education==5),('BA1',b.education==1),('industrial',b.industrial),
                               ('Boston',b.town_name.eq('Boston')),('Boston suburbs',b.region.eq('Boston metro excluding Boston'))]:
                if not mask.any():continue
                cols2=['P','G','A','A_proxy','P_rep','G_rep','pop_share','adult_share']
                by=['period','year']
                h=(b[mask].groupby(by)[cols2].sum()/b.groupby(by)[cols2].sum()*100)
                h['gap']=h.P-h.G
                h['tilt']=h.G-h.A
                h['rep_gap']=h.P_rep-h.G_rep
                p=h.groupby(level=0).mean()
                delta=p.loc['late']-p.loc['early']
                cases.append(dict(series=series,sample=sample,group=group,early_n=len(h.loc['early']),late_n=len(h.loc['late']),
                                  **delta.to_dict()))
    save(cases,'geography/changes')
    stability=[]
    for ser,f in t.groupby('series'):
        blocks={str(k):x.set_index('town_id') for k,x in f.groupby('year')}
        if ser!='Senate special':
            for period,m in f.groupby('period'):
                blocks[period]=m.groupby('town_id')[['P','G','A','relative','dem2','gap','ba','adult00']].mean()
        for i,b in blocks.items():
            for j,c in blocks.items():
                if i>=j or i.isdigit()!=j.isdigit():continue
                h=dict(series=ser,first=i,second=j)
                for var in ['P','G','gap','relative','dem2']:
                    h[var+'_spearman']=b[var].rank().corr(c[var].rank())
                    h[var+'_weighted']=corr(b[var],c[var],b.adult00)
                stability.append(h)
    save(stability,'geography/stability')
    d=[]
    for ser in ['State','Presidential']:
        b=t[t.series==ser]
        for y,x in b.groupby('year'):
            s=b[b.year==b.year.min()].sort_values('town_id')
            x=x.sort_values('town_id')
            for k in ['P','G','A']:
                w0,w1=s[k].values/100,x[k].values/100
                q0,q1=s.ba00.values,x.ba.values
                comp=(w1-w0)@((q0+q1)/2)
                within=(w0+w1)@((q1-q0)/2)
                assert np.isclose(comp+within,w1@q1-w0@q0)
                d.append(dict(series=ser,year=y,weight=k,vintage=x.vintage.iloc[0],start=w0@q0,current=w1@q1,
                              new_places_only=w1@q0,changing_places_only=w0@q1,composition=comp,within=within))
    save(d,'geography/education_decomposition')

def regress(df,features,fe,wt,tag):
    # Weighted alternating projections remove only fixed effects, leaving an explicit design matrix.
    a=df.dropna(subset=features+['per1000']).copy()
    w=(a.registered.to_numpy() if wt else np.ones(len(a)))
    yx=a[['per1000']+features].to_numpy(float,copy=True)
    groups=[pd.factorize(a[k])[0] for k in fe]
    for iteration in range(1000):
        prev=yx.copy()
        for g in groups:
            den=np.bincount(g,weights=w)
            yx-=np.column_stack([np.bincount(g,weights=w*col)/den for col in yx.T])[g]
        if abs(prev-yx).max()<1e-8:break
    else:raise ValueError('FE did not converge')
    y,X=yx[:,0],yx[:,1:]
    keep=np.std(X,axis=0)>1e-7
    X=X[:,keep]
    features=np.array(features)[keep]
    b,_,rank,_=np.linalg.lstsq(X*np.sqrt(w[:,None]),y*np.sqrt(w),rcond=None)
    assert rank==len(b),tag
    resid=y-X@b
    bread=np.linalg.inv((X.T*w)@X)
    U=w[:,None]*X*resid[:,None]
    se={}
    for level in ['county_name','town_id','date']:
        score=pd.DataFrame(U).groupby(a[level].values).sum().to_numpy()
        n=len(score)
        se[level]=np.sqrt(np.maximum(0,np.diag(bread@score.T@score@bread)*n/(n-1)))
    stats=dict(n=len(w),dates=a.date.nunique(),within_r2=1-(w@resid**2)/(w@y**2),weight='registered' if wt else 'equal',fixed_effects='+'.join(fe))
    return [dict(**tag,**stats,term=v,beta=b[i],**{'se_'+k:s[i] for k,s in se.items()}) for i,v in enumerate(features)]

def models(t):
    a=t[t.registered>0].copy()
    a['log2_density']=np.log2(a.density)
    for c in ['ba00','mfg00','ba','owner','65plus','income_rank','hisp','nh_black','nh_asian']:
        a[c+'_10']=a[c]/10
    for p in ['middle','late']:
        for v in ['ba00_10','log2_density','mfg00_10']:
            a[p+'_'+v]=a[v]*a.period.eq(p)
    base=['ba00_10','log2_density','mfg00_10']
    interactions=[p+'_'+v for p in ['middle','late'] for v in base]
    controls=['ba_10','65plus_10','income_rank_10','owner_10','hisp_10','nh_black_10','nh_asian_10']
    out=[]
    for name,x in [('State',a[a.series=='State']),('Presidential',a[a.series=='Presidential']),('All',a)]:
        for wt in [True,False]:
            for tag,add in [('baseline',[]),('demographics',controls),('competition',controls+['d_house','r_house'])]:
                for fe in [['date'],['date','town_id']]:
                    out+=regress(x,base+interactions+add,fe,wt,dict(series=name,spec=tag,sample='all'))
            for tag,sub in [('no Boston',x[x.town_name!='Boston']),('no campuses',x[~x.large_campus]),
                             ('small MOE',x[x.ba_moe.fillna(0)<=10]),('no 2020',x[x.year!=2020])]:
                out+=regress(sub,interactions+controls+['d_house','r_house'],['date','town_id'],wt,dict(series=name,spec='competition',sample=tag))
    save(out,'models/participation')

if __name__=='__main__':
    t=read_panel()
    aggregates(t)
    models(t)
