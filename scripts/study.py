"""Rebuild the electoral geography and election metadata. Percentages are on a 0–100 scale."""
import itertools
import numpy as np
import pandas as pd
from common import ROOT, PROCESSED, load_towns

OUT=ROOT/'analysis'
def read(path):
    return pd.read_parquet(PROCESSED/(path+'.parquet'))

def save(t,name):
    p=OUT/(name+'.csv')
    p.parent.mkdir(exist_ok=True,parents=True)
    pd.DataFrame(t).to_csv(p,index=False,float_format='%.9g')

def share(v):
    return v*100/v.sum()

def corr(x,y,w):
    a=np.array([x,y,w],float)
    x,y,w=a[:,np.isfinite(a).all(axis=0)&(a[2]>0)]
    if len(x)<3: return np.nan
    x=x-np.average(x,weights=w)
    y=y-np.average(y,weights=w)
    norm=np.sqrt((w*x*x).sum()*(w*y*y).sum())
    return (w*x*y).sum()/norm if norm else np.nan

def quintile(x,w):
    a=w.loc[x.sort_values().index]
    return ((a.cumsum()-a)/a.sum()*5).astype(int)+1

def demographics():
    t=load_towns().set_index('town_id').sort_index()
    t=t[['town_name','lat','lon','county_name','necta_2020_code','necta_2020_lsad','necta_2020_title']]
    t['region']=np.select([t.town_name.eq('Boston'),t.necta_2020_code.eq(71650),t.necta_2020_lsad.eq('M5'),t.necta_2020_lsad.eq('M6')],
        ['Boston','Boston metro excluding Boston','Other metro','Micropolitan'],'Outside NECTAs')
    dec=read('census/decennial_municipal').query('census_year==2000').set_index('town_id')
    sf=read('census/dec2000_sf3_municipal').set_index('town_id')
    t['adult00']=dec.pop_18plus
    t['pop00']=dec.pop_total
    t['density']=dec.pop_density_sqmi_aland2020
    t['ba00']=sf.pct_edu_ba_plus
    t['mfg00']=sf.pct_ind_manufacturing
    t['college00']=dec.pct_gq_college
    for col,abbr in [('ba00','education'),('density','density_band'),('mfg00','manufacturing')]:
        t[abbr]=quintile(t[col],t.adult00)
    t['industrial']=(t.manufacturing==5)&(t.pop00>=35000)
    t['large_campus']=t.college00>=10
    assert t.industrial.sum()==10 and len(t)==351
    save(t.reset_index(),'towns')
    t['adult_share00']=share(t.adult00)
    acs=read('census/acs5_municipal')
    pep=read('census/pep_municipal_annual').set_index('town_id')
    out={}
    for y in range(2000,2027):
        v=max(z for z in (2000,2009,2014,2019,2024) if z<=y)
        a=acs.loc[acs.vintage==v].set_index('town_id') if v>2000 else sf
        b=a if v>2000 else dec
        x=t.copy()
        x['vintage']=v
        x['pop_share']=share(pep['pop_'+str(min(2025,y))])
        x['adult_share']=share(b.pop_18plus)
        x['ba']=a.pct_edu_ba_plus
        x['ba_moe']=a.get('pct_edu_ba_plus_moe',np.nan)
        x['income_rank']=a.med_hh_income.rank(pct=True)*100
        x['owner']=a.pct_owner_occ
        for n in ['65plus','hisp','nh_black','nh_asian']:x[n]=b['pct_'+n]
        out[y]=x
    return out

def elections():
    v=read('elections/returns_municipal_long')
    idx=read('elections/elections_index').set_index('election_id')
    c=v[v.choice_type=='candidate']
    totals=v[v.choice_type=='total_votes_cast'].set_index(['election_id','town_id']).votes
    assert not totals.index.has_duplicates and totals.notna().all()
    placed=c.groupby(['election_id','choice']).votes.sum().rename('votes').reset_index()
    placed['named_pct']=placed.groupby('election_id').votes.transform(share)
    placed=placed.join(idx[['stage','date','office','district','year']],on='election_id')
    # Withdrawals relevant to the 5% and 10% screens. Include the votes in named totals.
    dropped=['Sonia Rosa Chang-Diaz','Quentin Palfrey']
    placed['withdrawn_flag']=((placed.year==2022)&placed.choice.isin(dropped)&placed.stage.eq('Democratic Primary')) | (
        placed.year.eq(2020)&placed.office.eq('President')&placed.choice.str.contains('Buttigieg|Klobuchar|Steyer|Yang|Booker|Patrick|Bennet|Delaney'))
    placed['withdrawn_flag'] |= (placed.year==2002)&placed.choice.str.contains('Grossman')
    placed['withdrawn_flag'] |= placed.year.eq(2008)&placed.office.eq('President')&placed.choice.str.contains('Edwards|Biden|Dodd|Richardson')
    for k in (5,10):
        placed['field'+str(k)]=((placed.named_pct>=k)&~placed.withdrawn_flag).groupby(placed.election_id).transform('sum')
        idx['contest'+str(k)]=idx.index.isin(placed.loc[placed['field'+str(k)]>=2,'election_id'])
    idx['exact_difference']=totals.groupby(level=0).sum()-idx.n_total_votes.astype(float)
    save(placed[placed.stage.str.contains('Primary')],'choices/fields')
    save(idx.reset_index().drop(columns=['wide_file']),'checks/elections')
    return idx,c,totals

def build():
    cal=pd.read_csv(ROOT/'docs/PRIMARY_CALENDAR.csv')
    dem=demographics()
    idx,c,totals=elections()
    direct=read('registration_turnout/turnout_town_party')
    turnout=read('registration_turnout/turnout_town')
    reg=read('registration_turnout/enrollment_town')
    ref=read('registration_turnout/turnout_statewide')
    audits=[];result=[];matched=[]
    for r in cal.itertuples():
        date=r.primary_date
        y=int(date[:4])
        a=dem[y].copy()
        a['date']=date
        a['series']=r.series
        a['year']=y
        a['period']='early' if y<=2006 else 'middle' if y<=2018 else 'late'
        a['general']=r.comparison_office
        a['gen_id']=ge=r.comparison_election_id
        a['primary_ids']=r.pd43_election_ids
        ids=list(map(int,r.pd43_election_ids.split('|')))
        e=idx[idx.date==date]
        def sum_town(choices):
            return totals.loc[list(choices),:].groupby(level='town_id').sum()
        for party,prefix in [('Democratic','d'),('Republican','r')]:
            f=e[e.stage.str.contains(party+' Primary')]
            states=f[f.district=='Statewide']
            h=f[f.office=='U.S. House']
            sel=ids if prefix=='d' else (states.index[:1] if len(states) else h.index)
            a[prefix+'_ids']='|'.join(map(str,sel))
            a[prefix+'_ballots']=sum_town(sel) if len(sel) else np.nan
            di=direct[(direct.election_date==date)&(direct.party==party)].set_index('town_id').ballots_cast
            a[prefix+'_direct']=len(di)==351
            if len(di)==351:
                assert np.all(a[prefix+'_ballots']==di.reindex(a.index)), (date,party)
                a[prefix+'_ballots']=di
            a[prefix+'_contests']=int(states.contest10.sum())
            a[prefix+'_house']=0.
            if len(h):
                htot=sum_town(h.index)
                if h.contest10.any():
                    a[prefix+'_house']=(sum_town(h.index[h.contest10])/htot).fillna(0)
            a[prefix+'_ge']=c[(c.election_id==ge)&(c.party==party)].groupby('town_id').votes.sum()
        assert a.d_ballots.sum()==r.pd43_town_sum and a.d_ge.notna().all()
        a['ge_proxy']=totals.loc[ge]
        td=turnout[turnout.election_date==r.comparison_date].set_index('town_id')
        a['ge_source']='turnout' if len(td)==351 else 'office'
        a['all_ge']=td.ballots_cast if len(td)==351 else a.ge_proxy
        rr=reg[reg.election_date==date].set_index('town_id')
        for name,src in [('registered','registered_total'),('enrolled','harm_dem'),('unenrolled','harm_unenrolled'),('gop_enrolled','harm_rep')]:
            a[name]=rr[src].astype(float)
        for dest,raw in [('P','d_ballots'),('G','d_ge'),('A','all_ge'),('A_proxy','ge_proxy'),('P_rep','r_ballots'),('G_rep','r_ge'),('E','enrolled'),('R','registered'),('U','unenrolled')]:
            a[dest]=share(a[raw])
        a['gap']=a.P-a.G
        a['tilt']=a.G-a.A
        a['rep_gap']=a.P_rep-a.G_rep
        a['dem2']=100*a.d_ge/(a.d_ge+a.r_ge)
        a['relative']=a.P/a.G.replace(0,np.nan)
        a['per1000']=1000*a.d_ballots/a.registered
        a['enrollment_pct']=100*a.enrolled/a.registered
        # Independent, same-office comparisons. A Senate special has its own general.
        for num,row in idx[(idx.date==r.comparison_date)&(idx.district=='Statewide')&idx.stage.str.endswith('General Election')].iterrows():
            b=c[(c.election_id==num)&(c.party=='Democratic')].groupby('town_id').votes.sum()
            if len(b)!=351 or not b.sum():continue
            m=a[['town_name','date','series','year','education','industrial','region','P']].copy()
            m['office']=row.office
            m['G']=share(b)
            m['gap']=m.P-m.G
            m['general_id']=num
            m['same_office']=bool(((e.office==row.office)&e.stage.str.contains('Democratic')).any())
            matched.append(m.reset_index())
        official=ref[ref.election_date==r.comparison_date].total_votes_cast
        audits.append(dict(date=date,series=r.series,primary_sum=a.d_ballots.sum(),metadata_delta=idx.loc[ids,'exact_difference'].sum(),
            party_direct=a.d_direct.iloc[0],towns_with_enrollment=len(rr),official_general=official.iloc[0] if len(official) else np.nan,
            proxy=a.ge_proxy.sum(),all_general=a.all_ge.sum(),source=a.ge_source.iloc[0],
            proxy_towns_differing=(a.ge_proxy!=a.all_ge).sum() if len(td)==351 else np.nan,
            unmatched_republican=a.r_ballots.isna().sum(),gop_general_missing=a.r_ge.isna().sum()))
        result.append(a.reset_index())
    panel=pd.concat(result,ignore_index=True)
    assert len(panel)==8073 and not panel.duplicated(['town_id','date']).any()
    assert np.allclose(panel.groupby('date')[['P','G','A']].sum(),100)
    assert np.allclose(panel.P,panel.A+panel.tilt+panel.gap)
    save(panel,'municipal_panel')
    save(pd.concat(matched),'geography/general_alternatives')
    save(audits,'checks/ballots')
    return panel

if __name__=='__main__':build()
