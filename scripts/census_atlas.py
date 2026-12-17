"""Municipal explorer of Massachusetts Census and election patterns.

Run from a clean checkout after the existing aggregate analysis has been built.
No network, individual records, or supplementary packages are required.
"""
import json
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd

from study import OUT, PROCESSED, read, save

FOLDER = OUT/'atlas'
IDS = pd.Index(range(1, 352), name='town_id')
VINTAGES = [2000, 2009, 2014, 2019, 2024]
# Choose comparable constructs rather than counts or sums of overlapping categories.
FEATURES = {
    'pct_edu_ba_plus': 'Bachelor’s or higher · ages 25+',
    'pct_edu_grad': 'Graduate degree · ages 25+',
    'pct_edu_ba': 'Bachelor’s only · ages 25+',
    'pct_edu_some_college': 'Some college or associate degree · ages 25+',
    'pct_edu_hs': 'High school only · ages 25+',
    'pct_edu_lt_hs': 'Less than high school · ages 25+',
    'pct_renter_occ': 'Renter-occupied households',
    'med_home_value': 'Median owner-occupied home value',
    'med_hh_income': 'Median household income',
    'per_capita_income': 'Income per person',
    'pct_poverty': 'Poverty rate',
    'unemployment_rate': 'Unemployment rate',
    'pct_under18': 'Residents under 18',
    'pct_18_29': 'Residents aged 18–29',
    'pct_30_44': 'Residents aged 30–44',
    'pct_45_64': 'Residents aged 45–64',
    'pct_65plus': 'Residents aged 65+',
    'pct_foreign_born': 'Foreign-born residents',
    'pct_naturalized': 'Naturalized residents',
    'pct_noncitizen': 'Noncitizen residents',
    'pct_hisp': 'Hispanic or Latino residents',
    'pct_nh_asian': 'Asian residents · non-Hispanic',
    'pct_nh_black': 'Black residents · non-Hispanic',
    'pct_nh_white': 'White residents · non-Hispanic',
    'pct_commute_transit': 'Public transit to work',
    'pct_commute_walked': 'Walk to work',
    'pct_commute_bicycle': 'Cycle to work',
    'pct_commute_drove_alone': 'Drive alone to work',
    'pct_commute_wfh': 'Work from home',
    'pct_occ_service': 'Service occupations',
    'pct_occ_sales_office': 'Sales and office occupations',
    'pct_occ_prod_transp_moving': 'Production, transport and moving jobs',
    'pct_ind_manufacturing': 'Manufacturing employment',
    'pct_ind_construction': 'Construction employment',
    'pct_ind_retail': 'Retail employment',
    'pct_ind_transp_util': 'Transport, warehousing and utilities',
    'pct_ind_information': 'Information sector',
    'pct_ind_finance_re': 'Finance, insurance and real estate',
    'pct_ind_prof_sci_mgmt_admin': 'Professional and business services',
    'pct_ind_educ_health_social': 'Education, health and social services',
    'pct_ind_arts_ent_food': 'Arts, recreation, lodging and food',
    'pct_ind_public_admin': 'Public administration',
    'pct_gq_college': 'College housing residents',
    'pct_vacant': 'Vacant housing units',
    'log_density': 'Population density',
}
BA = 'pct_edu_ba_plus'
MONEY = ['med_home_value','med_hh_income','per_capita_income']
DEC = ['pct_gq_college','pct_vacant']
N = len(IDS)


def load(name):
    return pd.read_csv(OUT/(name+'.csv'))


def towns(d):
    if 'town_id' in d:
        d = d.set_index('town_id')
    assert d.index.is_unique and set(d.index)==set(IDS)
    return d.reindex(IDS)


def vintage(year):
    return max(v for v in VINTAGES if v<=year)


def census():
    dec = read('census/decennial_municipal')
    sf = towns(read('census/dec2000_sf3_municipal'))
    acs = read('census/acs5_municipal')
    frames, margins = {}, {}
    for v in VINTAGES:
        dy = v//10*10
        b = towns(dec[dec.census_year==dy])
        a = sf if v==2000 else towns(acs[acs.vintage==v])
        x, m = pd.DataFrame(index=IDS), pd.DataFrame(index=IDS)
        for k in FEATURES:
            src = b if k in DEC or (v==2000 and k not in sf) else a
            if k=='log_density':
                x[k] = np.log2(src.pop_density_sqmi_aland2020)
            else:
                x[k] = src[k]
            if k+'_moe' in src:
                m[k] = src[k+'_moe']
            else:
                m[k] = np.nan
        assert x.notna().sum().min()>=349
        frames[v], margins[v] = x.astype(float), m.astype(float)
    return frames,margins


def outcomes():
    """Every variable is a town-level rate or difference with its own denominator."""
    results, data, weights = {}, {}, {}
    def add(k,group,year,label,series,y,w,unit='%',base=None,kind='level'):
        assert k not in results
        values = y.reindex(IDS).to_numpy(dtype=float)
        den = w.reindex(IDS).to_numpy(dtype=float)
        ok = np.isfinite(values)&np.isfinite(den)&(den>0)
        assert ok.sum()>=345,(k,ok.sum())
        data[k] = np.where(ok,values,np.nan)
        weights[k] = np.where(ok,den,0)
        results[k]=dict(group=group,year=year,label=label,series=series,
                        vintage=vintage(year),unit=unit,base=base or year,kind=kind)
    panel = load('municipal_panel')
    for date,h in panel.groupby('date'):
        a=towns(h)
        y=int(date[:4])
        stage={'State':'September','Presidential':'Presidential','Senate special':'Senate special'}[a.series.iloc[0]]
        code={'September':'sep','Presidential':'spring','Senate special':'special'}[stage]
        desc=f'{y} {stage}'
        if a.registered.notna().all():
            for party,p in [('Democratic','d'),('Republican','r')]:
                add(f'{p}rate_{code}_{y}','Primary participation',y,desc+' · '+party+' ballots per 1,000 registered',
                    p+'rate_'+code,1000*a[p+'_ballots']/a.registered,a.registered,'per 1,000')
        add(f'dmix_{code}_{y}','Primary participation',y,desc+' · D share of D + R ballots','dmix_'+code,
            100*a.d_ballots/(a.d_ballots+a.r_ballots),a.d_ballots+a.r_ballots)
        add(f'rep_{code}_{y}','Primary representation',y,desc+' · relative Democratic primary weight','rep_'+code,
            100*(a.relative-1),a.d_ge,'relative %')
        if code=='sep':
            off=a.general.iloc[0]
            add('general_'+str(y),'General elections',y,f'{y} {off} · Democratic two-party share',off,
                a.dem2,a.d_ge+a.r_ge)
    enrollment=read('registration_turnout/enrollment_town')
    for date,h in enrollment[enrollment.election_type=='state_election'].groupby('election_date'):
        a=towns(h)
        y=int(date[:4])
        for code,lab in [('dem','Democratic'),('rep','Republican'),('unenrolled','Unenrolled')]:
            add(f'{code}reg_{y}','Registration',y,f'{y} November · {lab} registration',code+'reg',
                100*a['harm_'+code]/a.registered_total,a.registered_total)
    turnout=read('registration_turnout/turnout_town')
    for date,h in turnout[turnout.election_type=='state_election'].groupby('election_date'):
        a=towns(h)
        y=int(date[:4])
        add(f'turn_{y}','November turnout',y,f'{y} November · turnout','turn',
            100*a.ballots_cast/a.registered_voters,a.registered_voters)
        for k,lab in [('mail','mailed'),('early','early in person'),('election_day','cast on election day')]:
            if a['ballots_'+k].notna().all():
                add(f'{k}_{y}','November turnout',y,f'{y} November · ballots {lab}',k,
                    100*a['ballots_'+k]/a.ballots_cast,a.ballots_cast)
    ev=read('elections/returns_municipal_long')
    se=ev[(ev.office=='U.S. Senate')&ev.stage.str.endswith('General Election')&ev.party.isin(['Democratic','Republican'])]
    for eid,h in se.groupby('election_id'):
        tab=h.pivot_table(index='town_id',columns='party',values='votes',aggfunc='sum')
        if set(tab.columns)!={'Democratic','Republican'}:continue
        y=int(h.year.iloc[0])
        spec='Special' in h.stage.iloc[0]
        add(f'sen_{eid}','General elections',y,f'{y} U.S. Senate'+(' special' if spec else '')+' · Democratic two-party share',
            'senate_special' if spec else 'senate',100*tab.Democratic/tab.sum(axis=1),tab.sum(axis=1))
    cand=load('choices/candidates')
    votes=load('choices/town_votes')
    cand=cand[(cand.vote_pct>=5)&~cand.name.eq('Sanders + Warren')]
    for eid,sub in cand.groupby('election_id'):
        r=sub.iloc[0]
        y=int(r.year)
        desc=str(y)+' '+r.office+(' special' if r.special else '')
        for i,row in enumerate(sub.sort_values('vote_pct',ascending=False).itertuples()):
            z=towns(votes[votes.key==f'{eid} {row.name}'])
            code='markey_'+str(y) if row.name=='Edward J. Markey' else f'c{eid}_{i}'
            add(code,'Democratic candidates',y,desc+' · '+row.name,'candidate_'+row.name,z.pct,z.named)
            if code in ('markey_2020','markey_2026'):
                reg=pd.Series(weights[f'drate_sep_{y}'],index=IDS)
                add(f'mrate_{y}','Primary participation',y,f'{y} · Markey votes per 1,000 registered',
                    'mrate',1000*z.votes/reg,reg,'per 1,000')
        add(f'blank_{eid}','Primary blanks',y,desc+' · blank ballots','blank_'+r.office,100*z.blanks/z.ballots,z.ballots)
    questions=read('ballot_questions/ballot_questions_municipal_wide')
    codebook=load('policy/codebook').set_index('question_id')
    for qid,h in questions[questions.scope=='statewide'].groupby('question_id'):
        a=towns(h)
        r=codebook.loc[qid]
        y=int(r.year)
        n=int(r.question_number)
        for k in ['yes','blanks']:
            lab=f'{y} Q{n} · '+r.yes_effect
            d=a.yes+a.no if k=='yes' else a.total_votes_cast
            add(f'{k}_{y}_{n}','Ballot questions · Yes' if k=='yes' else 'Ballot questions · blank',y,
                lab,f'{k}_{y}_{n}',100*a[k]/d,d)
    for year,h in ev[(ev.office=='President')&(ev.stage=='Democratic Primary')].groupby('year'):
        z=towns(h.pivot_table(index='town_id',columns='choice_type',values='votes',aggfunc='sum'))
        if 'no_preference' in z and z.no_preference.sum()>0:
            add(f'no_pref_{year}','Primary participation',int(year),f'{year} President · Democratic no preference',
                'no_preference',100*z.no_preference/z.total_votes_cast,z.total_votes_cast)
    # Difference between shares within this town. Keep election types aligned.
    def change(name,old,new,label):
        x,y=results[old],results[new]
        add(name,'Electoral change',y['year'],label,'change_'+name,
            pd.Series(data[new]-data[old],index=IDS),pd.Series(np.sqrt(weights[old]*weights[new]),index=IDS),
            'points' if x['unit']=='%' else x['unit'],x['year'],'change')
        results[name].update(before=old,after=new)
    for a,b in [(2000,2024),(2008,2024),(2012,2016),(2016,2020),(2020,2024),(2016,2024),(2002,2026),(2018,2022),(2022,2026)]:
        change(f'dem_{a}_{b}',f'general_{a}',f'general_{b}',f'{a}–{b} · '+results[f'general_{a}']['series']+' Democratic share')
    for code,lab in [('dem','Democratic'),('rep','Republican'),('unenrolled','Unenrolled')]:
        change(f'{code}reg_change',f'{code}reg_2004',f'{code}reg_2026','2004–26 · '+lab+' registration')
    for a,b in [(2016,2024),(2020,2024),(2018,2026)]:
        change(f'turn_{a}_{b}',f'turn_{a}',f'turn_{b}',f'{a}–{b} · November turnout')
    for code,lab in [('drate_sep','Democratic primary ballots per 1,000'),
                     ('rrate_sep','Republican primary ballots per 1,000'),
                     ('dmix_sep','Democratic share of D + R primary ballots')]:
        for a,b in [(2006,2026),(2014,2026),(2020,2026)]:
            change(f'{code}_{a}_{b}',f'{code}_{a}',f'{code}_{b}',f'{a}–{b} · September '+lab)
    change('markey_change','markey_2020','markey_2026','2020–26 · Markey primary share')
    change('mrate_change','mrate_2020','mrate_2026','2020–26 · Markey votes per 1,000 registered')
    change('markey_long','markey_2013','markey_2026','2013–26 · Markey primary share')
    return results,pd.DataFrame(data,index=IDS),pd.DataFrame(weights,index=IDS)


def deltas(results, frames):
    # Use the last completed window at each endpoint. Rank dollars within each window.
    for meta in results.values():
        if meta['kind']!='change':
            continue
        a,b=vintage(meta['base']),meta['vintage']
        if a==b:
            continue
        key=f'{a}-{b}'
        meta['delta']=key
        if key not in frames:
            d=frames[b]-frames[a]
            for k in MONEY:
                d[k]=100*(frames[b][k].rank(pct=True)-frames[a][k].rank(pct=True))
            if a//10==b//10:
                d=d.drop(columns=DEC)
            frames[key]=d


def corr(x,y,w):
    """One or more columns against a single outcome, optionally with column-specific weights."""
    w=w[:,None] if w.ndim==1 else w
    w=w/w.sum(axis=0)
    a=x-(w*x).sum(axis=0)
    b=y[:,None]-(w*y[:,None]).sum(axis=0)
    return ((w*a*b).sum(axis=0)/np.sqrt((w*a*a).sum(axis=0)*(w*b*b).sum(axis=0)))


def fit(z,x,y,w):
    """Residualize all features and the outcome on the same controls, on a common sample."""
    data=np.column_stack((y,x))
    sw=np.sqrt(w[:,None])
    beta=np.linalg.lstsq(z*sw,data*sw,rcond=None)[0]
    residual=data-z@beta
    a,b=residual[:,1:],residual[:,0]
    xx=(w[:,None]*a**2).sum(axis=0)
    xy=(w[:,None]*a*b[:,None]).sum(axis=0)
    return beta,xy/np.sqrt(xx*(w@b**2)),xy/xx


@cache
def borders():
    import geopandas as gp
    g=towns(gp.read_file(PROCESSED/'geography/ma_municipalities.geojson').to_crs(26986))
    i,j=g.sindex.query(g.geometry,predicate='intersects')
    i,j=i[i<j],j[i<j]
    lines=g.geometry.boundary.array
    shared=lines[i].intersection(lines[j]).length
    return pd.DataFrame(dict(left=i+1,right=j+1,meters=shared)).query('meters>=100').sort_values(['left','right'])


def screen(x,y,w,z,county,boston,keep_towns):
    _,partial,slope=fit(z,x,y,w)
    indicators=(county[:,None]==np.unique(county)[1:]).astype(float)
    within=fit(np.column_stack((z,indicators)),x,y,w)[1]
    keep=~boston
    no_city=fit(z[keep],x[keep],y[keep],w[keep])[1]
    # Index each shared boundary once. A through-origin fit on pair differences
    # is equivalent to including both directions of every edge and an intercept.
    to_local=np.where(keep_towns,keep_towns.cumsum()-1,-1)
    l,r=to_local[borders()[['left','right']].to_numpy().T-1]
    valid=(l>=0)&(r>=0)
    l,r=l[valid],r[valid]
    pair_w=2*w[l]*w[r]/(w[l]+w[r])
    local=fit(z[l,1:]-z[r,1:],x[l]-x[r],y[l]-y[r],pair_w)[1]
    # Each column gets its own one-feature model. Refit even the controls in each training fold.
    baseline,extended,loo,slopes=[],[],[],[]
    for c in np.unique(county):
        test=county==c
        train=~test
        beta,r,b=fit(z[train],x[train],y[train],w[train])
        loo.append(r)
        slopes.append(b)
        control=z[test]@beta
        e=y[test]-control[:,0]
        e1=e[:,None]-(x[test]-control[:,1:])*b
        baseline.append(w[test]@e**2)
        extended.append((w[test,None]*e1**2).sum(axis=0))
    base=np.array(baseline)[:,None]
    model=np.array(extended)
    rmse0=np.sqrt(base.sum()/w.sum())
    rmse=np.sqrt(model.sum(axis=0)/w.sum())
    return dict(n=len(y),r=corr(x,y,w),town_r=corr(x,y,np.ones(len(w))),
                partial_r=partial,slope=slope,county_r=within,without_boston_r=no_city,
                neighbor_r=local,edges=len(l),
                loo_min=np.min(loo,axis=0),loo_max=np.max(loo,axis=0),
                slope_min=np.min(slopes,axis=0),slope_max=np.max(slopes,axis=0),
                base_rmse=rmse0,rmse=rmse,improvement=100*(1-rmse/rmse0),
                counties_better=(model<base).sum(axis=0))


def prior(meta):
    return max((y for y in range(2000,2025,4) if y<meta['base']),default=None)


def scan(results,frames,margins,values,weights,places):
    county=places.county_name.to_numpy()
    boston=(places.town_name=='Boston').to_numpy()
    blocks=[]
    for outcome,meta in results.items():
        y,w=values[outcome].to_numpy(),weights[outcome].to_numpy()
        q=prior(meta)
        for mode in (['level','delta'] if 'delta' in meta else ['level']):
            delta=mode=='delta'
            v=meta['delta'] if delta else meta['vintage']
            frame=frames[v]
            base=frames[vintage(meta['base'])] if delta else frame
            # For changes in demographics, also control for starting levels on both sides.
            if delta:
                groups=[[k] for k in frame]
            else:
                groups=[[k] for k in [BA,'log_density','med_hh_income']]
                groups.append([k for k in frame if k not in [BA,'log_density','med_hh_income']])
            for keys in groups:
                controls=[np.ones(N)]
                for k in [BA,'log_density']:
                    if delta or k not in keys:
                        controls.append(base[k])
                if q:
                    controls.append(values[f'general_{q}'])
                if delta:
                    controls.append(values[meta['before']])
                    if keys[0] not in (BA,'log_density'):
                        controls.append(base[keys[0]])
                z=np.column_stack(controls)
                x=frame[keys].to_numpy()
                ok=(w>0)&np.isfinite(z).all(axis=1)&np.isfinite(x).all(axis=1)
                a,b,t=x[ok],y[ok],w[ok]
                stats=screen(a,b,t,z[ok],county[ok],boston[ok],ok)
                if not delta:
                    stats['fixed_2000_r']=corr(frames[2000][keys].to_numpy()[ok],b,t)
                    moe=margins[v][keys].to_numpy()[ok]
                    threshold=np.where(np.isin(keys,MONEY),.25*a,10)
                    good=~np.isfinite(moe)|(moe<=threshold)
                    stats['precision_n']=good.sum(axis=0)
                    stats['precision_r']=corr(a,b,t[:,None]*good)
                blocks.append(pd.DataFrame(dict(outcome=outcome,feature=keys,mode=mode,
                                                census=v,prior_president=q,**stats)))
    return pd.concat(blocks,ignore_index=True)


def inputs():
    places=towns(load('towns'))
    frames,margins=census()
    results,values,weights=outcomes()
    deltas(results,frames)
    return results,frames,margins,values,weights,places


def split_swing(frame):
    """Average both possible orders of replacing the two vote totals in the share."""
    for kind in ['count','rate']:
        def at(year):
            scale=frame[f'reg{year}'] if kind=='rate' else 1
            return frame[f'm{year}']/scale,frame[f'opponent{year}']/scale
        m0,o0=at(2020)
        m1,o1=at(2026)
        def share(m,o):
            return 100*m/(m+o)
        frame[f'm_{kind}_pp']=((share(m1,o0)-share(m0,o0))+(share(m1,o1)-share(m0,o1)))/2
        frame[f'opponent_{kind}_pp']=((share(m0,o1)-share(m0,o0))+(share(m1,o1)-share(m1,o0)))/2
        assert np.allclose(frame[f'm_{kind}_pp']+frame[f'opponent_{kind}_pp'],frame.share_change)


def markey_gradients(t,base,frames,weights):
    """Fit the same linear model to the swing and its components so the slopes add."""
    cols=['share_change','m_count_pp','opponent_count_pp','m_rate_pp','opponent_rate_pp']
    ys=t[cols].to_numpy()
    w=weights.markey_change.to_numpy()
    rows=[]
    for region in ['Massachusetts','Essex','Plymouth','Bristol']:
        state=region=='Massachusetts'
        sample=np.ones(N,bool) if state else (t.county_name==region).to_numpy()
        block=t.county_name.to_numpy() if state else t.index.to_numpy()
        for year,start in [(2024,False),(2000,False),(2024,True)]:
            controls=base+([t.share2020] if start else [])
            design=np.column_stack([np.ones(N),*controls,frames[year][BA]/10])
            def estimate(rows):
                x=design[rows]
                sw=np.sqrt(w[rows,None])
                b=np.linalg.lstsq(x*sw,ys[rows]*sw,rcond=None)[0]
                return b[-1],np.sum(w[rows]*(ys[rows,0]-x@b[:,0])**2)
            slopes,sse=estimate(sample)
            omissions=np.array([estimate(sample&(block!=b))[0][0] for b in np.unique(block[sample])])
            mean=np.average(ys[sample,0],weights=w[sample])
            sst=w[sample]@(ys[sample,0]-mean)**2
            rows.append(dict(region=region,n=sample.sum(),ba_vintage=year,control_start=start,
                             **dict(zip(cols,slopes)),weighted_r2=1-sse/sst,
                             omit_unit='county' if state else 'town',
                             slope_min=omissions.min(),slope_max=omissions.max()))
    save(rows,'atlas/markey_gradients')


def followups(results,frames,margins,values,weights,places):
    """Revisit selected findings with additional controls, common weights and actual vote counts."""
    county=places.county_name.to_numpy()
    city=places.town_name.to_numpy()=='Boston'
    trends=[]
    for k,meta in results.items():
        if meta['kind']=='change' or meta['series'].startswith(('blank_','yes_','blanks_')):
            continue
        y=values[k].to_numpy()
        keep=np.isfinite(y)
        r=corr(frames[2000].to_numpy()[keep],y[keep],places.adult00.to_numpy()[keep])
        trends.append(pd.DataFrame(dict(series=meta['series'],outcome=k,year=meta['year'],
                                        feature=list(FEATURES),fixed_population_r=r)))
    trend=pd.concat(trends,ignore_index=True)
    save(trend[trend.groupby(['series','feature']).year.transform('nunique')>1],'atlas/trends')

    # Extract integer counts independently from the contest returns.
    raw=load('choices/town_votes')
    t=places[['town_name','county_name','education']].copy()
    for year,eid in [(2020,139797),(2026,172905)]:
        race=towns(raw[raw.key==f'{eid} Edward J. Markey'])
        t[f'm{year}']=race.votes
        t[f'opponent{year}']=race.named-race.votes
        t[f'reg{year}']=weights[f'mrate_{year}'].astype(int)
    numeric=t.columns[3:]
    total=t[numeric].sum().to_frame().T
    total.index=['Massachusetts']
    by_ba=t.groupby('education')[numeric].sum().rename(index=lambda i:f'BA group {i}')
    groups=pd.concat([total,by_ba,t.groupby('county_name')[numeric].sum()])
    for frame in [t,groups]:
        for year in (2020,2026):
            votes=frame[f'm{year}']
            frame[f'share{year}']=100*votes/(votes+frame[f'opponent{year}'])
            frame[f'rate{year}']=1000*votes/frame[f'reg{year}']
        for col in ['m','opponent','share','rate']:
            frame[col+'_change']=frame[col+'2026']-frame[col+'2020']
        split_swing(frame)
    t['presidential_change']=values.dem_2020_2024
    save(t.reset_index(),'atlas/markey_towns')
    save(groups.rename_axis('group').reset_index(),'atlas/markey_groups')

    rows=[]
    def test(k,label,factors,controls,keep=None):
        if keep is None:
            keep=np.ones(N,bool)
        x=np.column_stack(list(factors.values()))
        z=np.column_stack([np.ones(N),*controls])
        y,w=values[k].to_numpy(),weights[k].to_numpy()
        keep=keep&np.isfinite(z).all(axis=1)&np.isfinite(x).all(axis=1)
        stats=screen(x[keep],y[keep],w[keep],z[keep],county[keep],city[keep],keep)
        rows.append(pd.DataFrame(dict(outcome=k,model=label,feature=list(factors),**stats)))
    f=frames[2024]
    home=towns(load('choices/markey_towns').query('start==2020 and end==2026'))
    issues=towns(load('dimensions/town_scores'))
    base=[f.log_density,values.general_2016,home.home0,home.home1,home.markey]
    markey_gradients(t,base,frames,weights)
    extra={key:f[key] for key in ['per_capita_income','pct_65plus','pct_renter_occ','pct_ind_manufacturing']}
    extra.update({k:values[k] for k in ['dem_2020_2024','dem_2000_2024']})
    extra.update({k:issues[k] for k in ['modern_contrast','through_2018_contrast']})
    for k in ['markey_change','mrate_change']:
        test(k,'districts',{BA:f[BA]},base)
        test(k,'districts and BA',extra,base+[f[BA]])
        outside=~np.isin(county,['Essex','Bristol','Plymouth'])
        # Moulton’s district sits mostly in Essex. Keep any observed fractional exposures.
        test(k,'outside three counties',{BA:f[BA]},base,outside)
        test(k,'outside three counties and BA',extra,base+[f[BA]],outside)
    panel=load('municipal_panel')
    for year in [2006,*range(2010,2027,2)]:
        a=towns(panel[(panel.series=='State')&(panel.year==year)])
        k=f'drate_sep_{year}'
        b=frames[vintage(year)]
        z=[b[BA],b.log_density,values['general_'+str(prior(results[k]))],
           b.pct_poverty,a.enrollment_pct,a.d_house]
        test(k,'enrollment, poverty and House competition',{'pct_65plus':b.pct_65plus},z)
    q='yes_2026_7'
    test(q,'density only',{BA:f[BA]},[f.log_density])
    test(q,'density and income',{BA:f[BA]},[f.log_density,f.per_capita_income])
    test(q,'income and prior vote',{'pct_renter_occ':f.pct_renter_occ},
         [f[BA],f.log_density,f.per_capita_income,values.general_2024])
    # Does the striking cycling result depend on a handful of university towns?
    b=frames[2019]
    for k in ['c136227_2','yes_2020_2']:
        z=[b[BA],b.log_density,values.general_2016]
        test(k,'omit five largest bike shares',{'pct_commute_bicycle':b.pct_commute_bicycle},
             z,~b.index.isin(b.pct_commute_bicycle.nlargest(5).index))
        test(k,'college housing, rent and transit',{'pct_commute_bicycle':b.pct_commute_bicycle},
             z+[b.pct_gq_college,b.pct_renter_occ,b.pct_commute_transit])
        test(k,'local context',{'pct_commute_bicycle':b.pct_commute_bicycle},
             z+[b.pct_gq_college,b.pct_renter_occ,b.pct_commute_transit,b.pct_edu_grad,b.pct_18_29,
                b.pct_30_44,b.per_capita_income,b.pct_ind_educ_health_social])
    save(pd.concat(rows,ignore_index=True),'atlas/followups')


def render(results,frames,margins,values,weights,places,stats):
    from report import polygons
    shapes,height=polygons()
    assert len(shapes)==N and all(s['d'] for s in shapes)
    fields=['r','town_r','partial_r','county_r','without_boston_r','improvement','counties_better',
            'loo_min','loo_max','fixed_2000_r','precision_r','precision_n','n','neighbor_r','edges',
            'slope','slope_min','slope_max','base_rmse','rmse']
    def columns(frame,precision=5):
        return json.loads(frame.to_json(orient='split',double_precision=precision))['data']
    pairs={}
    for (k,mode),g in stats.groupby(['outcome','mode']):
        pairs[k+'_'+mode]=dict(zip(g.feature,columns(g[fields],10)))
    trend=load('atlas/trends')
    series={k:dict(zip(g.feature,g.fixed_population_r.round(5))) for k,g in trend.groupby('outcome')}
    def table(df,precision=5):
        return dict(zip(df.columns,columns(df.T,precision)))
    marks=towns(load('atlas/markey_towns'))
    data=dict(shape=shapes,h=height,names=places.town_name.tolist(),counties=places.county_name.tolist(),
              features=FEATURES,money=MONEY,dec=DEC,results=results,fields=fields,stats=pairs,
              edges=(borders()[['left','right']].to_numpy()-1).tolist(),
              trends=series,frames={str(k):table(v) for k,v in frames.items()},
              moe={str(k):table(v.dropna(axis=1,how='all'),3) for k,v in margins.items()},
              values=table(values),weights=table(weights,4),
              marks=table(marks[['m2020','m2026','opponent2020','opponent2026','m_count_pp','opponent_count_pp']]))
    template=Path(__file__).with_name('census_atlas.html').read_text()
    payload=json.dumps(data,separators=(',',':'),allow_nan=False,ensure_ascii=False).replace('</','<\\/')
    (FOLDER/'index.html').write_text(template.replace('__PAYLOAD__',payload))


def main():
    args=inputs()
    results,frames,margins,values,weights,places=args
    save(borders(),'atlas/borders')
    save(pd.DataFrame(results).T.rename_axis('outcome').reset_index(),'atlas/outcomes')
    save([dict(feature=k,label=v,unit='dollars' if k in MONEY else
               'log2 people per sq mi' if k=='log_density' else '%') for k,v in FEATURES.items()],'atlas/features')
    stats=scan(*args)
    save(stats,'atlas/correlations')
    followups(*args)
    render(*args,stats)
    print(f'{len(FEATURES)} features, {len(results)} election measures, {len(stats)} comparisons',flush=True)


def verify():
    """Check joins, missingness, vote accounting and cross-validation against direct regressions."""
    results,frames,_,values,weights,places=inputs()
    s=load('atlas/correlations')
    expected=sum(len(FEATURES) +
                 (len(frames[m['delta']].columns) if 'delta' in m else 0) for m in results.values())
    assert len(s)==expected and not s.duplicated(['outcome','mode','feature']).any()
    assert s.n.between(348,N).all() and s.counties_better.between(0,14).all()
    assert s[['r','town_r','partial_r','county_r','neighbor_r','loo_min','loo_max']].abs().le(1).all().all()
    assert s.edges.max()==len(borders()) and s.edges.min()>850
    assert (s.loo_min<=s.loo_max).all() and np.isfinite(s.improvement).all()
    assert np.allclose(frames[2000][BA],places.ba00)
    t=towns(load('atlas/markey_towns'))
    assert np.allclose(t.share_change,values.markey_change,atol=1e-6)
    assert np.allclose(t.rate_change,values.mrate_change,atol=1e-6)
    g=load('atlas/markey_gradients')
    assert len(g)==12
    for frame in (t,load('atlas/markey_groups'),g):
        for method in ('count','rate'):
            assert np.allclose(frame[f'm_{method}_pp']+frame[f'opponent_{method}_pp'],
                               frame.share_change,atol=1e-6)
    test=g.query("region=='Massachusetts' and ba_vintage==2024 and not control_start").iloc[0]
    ref=load('atlas/followups').query("outcome=='markey_change' and model=='districts'").iloc[0]
    for k in ['slope_min','slope_max','share_change']:
        assert np.isclose(test[k],10*ref['slope' if k=='share_change' else k])
    assert (int(t.m2020.sum()),int(t.m2026.sum()))==(782694,580628)
    gains=t[t.share_change>0]
    assert (len(gains),(gains.m_change<0).sum(),(gains.rate_change<0).sum())==(271,221,258)
    assert np.isclose(t.loc[t.town_name=='Lawrence','share_change'].item()-
                      t.loc[t.town_name=='Andover','share_change'].item(),54.71,atol=.01)
    # Check the matrix implementation against one-at-a-time WLS fitted from scratch.
    for k,key,mode in [('markey_change',BA,'level'),('yes_2026_7','med_hh_income','level'),
                       ('drate_sep_2006_2026','pct_65plus','delta'),('dmix_sep_2000','log_density','level')]:
        row=s[(s.outcome==k)&(s.feature==key)&(s['mode']==mode)].iloc[0]
        m=results[k]
        f=frames[m['vintage']]
        y=values[k]
        w=weights[k]
        if mode=='delta':
            x=frames[m['delta']][key]
            f=frames[vintage(m['base'])]
            z=pd.concat([f[[BA,'log_density',key]],values[m['before']]],axis=1)
        else:
            x=f[key]
            z=f[[i for i in [BA,'log_density'] if i!=key]].copy()
        z['intercept']=1
        if prior(m):
            z['pres']=values[f'general_{prior(m)}']
        ok=x.notna()&y.notna()&(w>0)
        c=np.cov(x[ok],y[ok],aweights=w[ok])
        assert ok.sum()==row.n and np.isclose(row.r,c[0,1]/np.sqrt(c[0,0]*c[1,1]))
        # Check local correlations separately, using both directions and centered residuals.
        adj=load('atlas/borders')
        adj=adj[adj.left.isin(x.index[ok])&adj.right.isin(x.index[ok])]
        assert len(adj)==row.edges
        i,j=adj.left.to_list()+adj.right.to_list(),adj.right.to_list()+adj.left.to_list()
        wt=1/(1/w.loc[i].to_numpy()+1/w.loc[j].to_numpy())
        design=z.loc[i].to_numpy()-z.loc[j].to_numpy()
        design[:,list(z.columns).index('intercept')]=1
        residuals=[]
        for variable in (x,y):
            difference=variable.loc[i].to_numpy()-variable.loc[j].to_numpy()
            b=np.linalg.lstsq(design*np.sqrt(wt[:,None]),difference*np.sqrt(wt),rcond=None)[0]
            residuals.append(difference-design@b)
        c=np.cov(*residuals,aweights=wt)
        assert np.isclose(row.neighbor_r,c[0,1]/np.sqrt(c[0,0]*c[1,1]))
        for design,ref in [(z,row.base_rmse),(z.assign(feature=x),row.rmse)]:
            err=0.
            slopes=[]
            for county in places.county_name.unique():
                train=ok&(places.county_name!=county)
                test=ok&(places.county_name==county)
                mult=w[train]**.5
                b=np.linalg.lstsq(design[train].mul(mult,axis=0),y[train]*mult,rcond=None)[0]
                slopes.append(b[-1])
                err+=w[test]@((y[test]-design[test]@b)**2)
            assert np.isclose(np.sqrt(err/w[ok].sum()),ref)
            if 'feature' in design:
                assert np.allclose([min(slopes),max(slopes)],[row.slope_min,row.slope_max])
    html=(FOLDER/'index.html').read_text()
    assert '__PAYLOAD__' not in html and len(html)>1_000_000
    return len(s)


if __name__=='__main__':
    main()
