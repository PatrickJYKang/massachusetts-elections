"""Diagnostics that distinguish ballot context, alternative weights and spatial dependence."""
import pandas as pd
import numpy as np
from study import OUT,save,corr

def main():
    a=pd.read_csv(OUT/'municipal_panel.csv').query("series=='State'").copy()
    generals=pd.read_csv(OUT/'geography/general_alternatives.csv').query("series=='State'")
    rng=np.random.default_rng(1924)
    x=a[a.year==2000].sort_values('town_id')
    # Five nearest town centroids. Latitude adjustment at 42 degrees N.
    loc=np.column_stack([x.lat,x.lon*np.cos(np.deg2rad(42))])
    k=np.argsort(((loc[:,None,:]-loc[None,:,:])**2).sum(axis=2),axis=1)[:,1:6]
    spatial=[]; education=[]; timing=[]; weights=[]
    for date,b in a.groupby('date'):
        b=b.sort_values('town_id')
        for var in ['gap','relative','dem2']:
            def moran(v):return (v*v[k].mean(axis=1)).sum()/(v@v)
            y=b[var].values
            assert np.isfinite(y).all()
            y=y-y.mean()
            v=moran(y)
            null=np.array([moran(rng.permutation(y)) for _ in range(499)])
            spatial.append(dict(date=date,variable=var,moran=v,upper_tail=(1+(null>=v).sum())/500))
        # Slope in the local P/G ratio, within 2000 density bands, weighted by G.
        for name,z in [('overall',b)]+list(b.groupby('density_band')):
            w=z.G
            q=z.ba00/10
            q=q-np.average(q,weights=w)
            education.append(dict(date=date,period=z.period.iloc[0],density=name,year=z.year.iloc[0],
                gradient=(w*q*z.relative).sum()/(w*q*q).sum()*100,n=len(z)))
    save(education,'models/density_gradients')
    save(spatial,'models/spatial')
    for period,b in a.groupby('period'):
        for sel,s in [('all',b),('contested',b[b.d_contests>0]),('no statewide contest',b[b.d_contests==0]),
                      ('presidential November',b[b.general=='President']),('gubernatorial November',b[b.general=='Governor'])]:
            if s.empty:continue
            by=s.groupby('year')
            gap=by.gap.agg(lambda v:v.abs().sum()/2)
            timing.append(dict(period=period,selection=sel,n=len(gap),distance=gap.mean(),mean_turnout=by.d_ballots.sum().mean()))
            for label,mask in [('BA5',s.education==5),('BA1',s.education==1),('industrial',s.industrial)]:
                pooled=100*s.loc[mask,'d_ballots'].sum()/s.d_ballots.sum()
                gp=100*s.loc[mask,'d_ge'].sum()/s.d_ge.sum()
                u=s[mask].groupby('year')[['P','G']].sum().mean()
                weights.append(dict(period=period,selection=sel,group=label,n=len(gap),equal_P=u.P,equal_G=u.G,
                        equal_gap=u.P-u.G,pooled_P=pooled,pooled_G=gp,pooled_gap=pooled-gp))
    save(timing,'geography/timing')
    save(weights,'geography/weighting')
    # Separating persistent geographic differences from one-election departures.
    spread=[]
    for (ser,per),b in pd.read_csv(OUT/'municipal_panel.csv').query("series != 'Senate special'").groupby(['series','period']):
        for party,col in [('Democratic','gap'),('Republican','rep_gap')]:
            g=b.pivot(index='town_id',columns='date',values=col)
            persistent=g.mean(axis=1).abs().sum()/2
            avg=g.abs().sum().mean()/2
            spread.append(dict(series=ser,period=per,party=party,elections=g.shape[1],
                 distance_of_mean_maps=persistent,mean_distance=avg,offset_across_years=avg-persistent))
    save(spread,'geography/persistence')
    # Manual incumbency coding for the competitive statewide Democratic sample.
    fields=pd.read_csv(OUT/'choices/fields.csv')
    fields=fields[(fields.district=='Statewide') & fields.stage.str.endswith('Democratic Primary') & (fields.field5>=2)].copy()
    incumbents={102548:'William Francis Galvin',103505:'John F. Kerry',131781:'William Francis Galvin',
                139797:'Edward J. Markey',152293:'William Francis Galvin',160657:'Joseph R. Biden, Jr.',172905:'Edward J. Markey'}
    fields['incumbent']=fields.election_id.map(incumbents).eq(fields.choice)
    assert fields.incumbent.sum()==len(incumbents)
    save(fields,'choices/competition_screen')
    choices=generals[generals.same_office].copy()
    choices['ba5']=choices.education==5
    choices['ba1']=choices.education==1
    out=[]
    for (date,office),m in choices.groupby(['date','office']):
        for col in ['ba5','ba1','industrial']:
            sel=m[m[col]]
            out.append(dict(date=date,office=office,group=col,P=sel.P.sum(),G=sel.G.sum(),gap=sel.gap.sum(),
                            distance=m.gap.abs().sum()/2))
    save(out,'geography/same_office')
    # Check how much local support still tracks education away from former districts.
    mark=[]
    m=pd.read_csv(OUT/'choices/markey_towns.csv').query('start==2020 and end==2026')
    m=m.merge(x[['town_id','ba00','density','mfg00','adult00','education','region','industrial']],on='town_id',validate='1:1')
    for tag,sub in [('all',m),('outside prior districts',m[(m.home0+m.home1+m.markey)==0]),
                    ('without Boston',m[m.region!='Boston'])]:
        for y,field,w in [(2020,'pct0','weight0'),(2026,'pct1','weight1')]:
            z=sub[['ba00','mfg00','density']].to_numpy(float,copy=True)
            z[:,:2]/=10
            z[:,2]=np.log2(z[:,2])
            z=np.column_stack([np.ones(len(z)),z])
            s=np.sqrt(sub[w].to_numpy())
            b=np.linalg.lstsq(z*s[:,None],sub[field].to_numpy()*s,rcond=None)[0]
            mark.append(dict(sample=tag,year=y,n=len(sub),weighted_correlation=corr(sub[field],sub.ba00,sub[w]),
                             education_per10=b[1],manufacturing_per10=b[2],density_doubling=b[3]))
    save(mark,'models/markey')
    # Geographic decomposition using enrollment change on observed primary dates only.
    s=pd.read_csv(OUT/'geography/group_elections.csv')
    s=s[(s.series=='State') & s.R.notna()].copy()
    s['population']=s.pop_share
    s['registration']=s.R-s.pop_share
    s['all_voting']=s.A-s.R
    s['general_coalition']=s.G-s.A
    s['primary']=s.P-s.G
    cols=['population','registration','all_voting','general_coalition','primary']
    assert np.allclose(s[cols].sum(axis=1),s.P)
    save(s[['date','group_type','group','P']+cols],'geography/registration_accounting')
    # Spot checks for policy weight identities and sources.
    v=pd.read_csv(OUT/'policy/results.csv')
    assert len(v[v.series=='State'])==54 and np.allclose(v.primary-v.november,v.contrast,atol=1e-6)
    u=pd.read_csv(OUT/'survey/ideology.csv')
    assert np.allclose(u[['very_lib','lib','moderate','cons','very_cons','unsure']].sum(axis=1),100)
    save([dict(year=2008,very_liberal=22,somewhat_liberal=37,college=61,
          source='https://abcnews.com/images/PollingUnit/MADemHorizontal.pdf'),
          dict(year=2020,very_liberal=27,somewhat_liberal=37,college=53,
          source='https://www.washingtonpost.com/elections/election-results/massachusetts-democratic-primary-live-results/')],'survey/exit_snapshots')
if __name__=='__main__':main()
