"""Compare common and domain-specific issue scores on held-out Massachusetts counties.

All inputs are aggregate tables tracked in this repository. Run after scripts/policy.py
and scripts/choices.py, or directly on a clean checkout. No network access needed.
"""
from dataclasses import dataclass
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd

from study import OUT, save

# IDs here are year * 10 + ballot number. The policy table already orients No votes.
ECON = (20144, 20221, 20243, 20245)
CIVIL = (20183, 20224)
OLD_E = (20063, 20144)
OLD_C = (20002, 20022, 20183)
PRIMARY_SET = (ECON, CIVIL)
PRE2020 = (OLD_E, OLD_C)
SETS = {
    'modern': PRIMARY_SET,
    'through_2018': PRE2020,
    'sick_time_and_equal_access': ((20144,), (20183,)),
    'same_ballot_2022': ((20221,), (20224,)),
    'labor_only': ((20144, 20243, 20245), CIVIL),
    'include_personal_liberties': (ECON, CIVIL + (20122, 20164, 20244)),
    'include_tax_cuts': (ECON + (20021, 20081, 20103, 20141), CIVIL),
}
TARGETS = ('Essex', 'Plymouth', 'Bristol')
YEARS = {2013: 124762, 2020: 139797, 2026: 172905}
SWING = 202026
BASE = 'dimensions/'


@dataclass
class Race:
    eid: int
    date: str
    office: str
    candidates: list
    y: np.ndarray  # municipalities x candidates, percentage points
    w: np.ndarray
    regular: bool
    district: np.ndarray | None = None

    @property
    def year(self):
        return int(self.date[:4])


def load_data():
    town = pd.read_csv(OUT/'towns.csv').set_index('town_id').sort_index()
    assert list(town.index) == list(range(1, 352))
    v = pd.read_csv(OUT/'policy/town_votes.csv')
    v['item'] = 10*v.year + v.number
    issues = v.pivot(index='town_id', columns='item', values='support').loc[town.index]
    assert issues.shape == (351, 54) and issues.notna().all().all()
    fields = pd.read_csv(OUT/'choices/competition_screen.csv')
    votes = pd.read_csv(OUT/'choices/town_votes.csv')
    votes = votes[~votes.key.str.endswith(' Sanders + Warren')].copy()
    votes['eid'] = votes.key.str.split(' ').str[0].astype(int)
    districts = pd.read_csv(OUT/'choices/markey_towns.csv').query('start==2020 and end==2026')
    town = town.join(districts.set_index('town_id')[['home0','home1','markey']],validate='1:1')
    panel = pd.read_csv(OUT/'municipal_panel.csv').set_index('town_id')
    # Common pre-2020 controls. No 2020 or 2026 primary outcomes in these features.
    town['pres16'] = panel[panel.date=='2016-03-01'].dem2
    demo = panel[panel.date=='2020-03-03']
    assert (demo.vintage == 2019).all()
    town['ba19'] = demo.ba
    town['income19'] = demo.income_rank.fillna(50)
    town['density_log'] = np.log2(town.density)
    races = []
    for eid, r in fields.groupby('election_id'):
        meta = r.iloc[0]
        if meta.field10 < 2:
            continue
        keys = [str(eid)+' '+n for n in r.choice]
        h = votes[votes.eid == eid]
        raw = h.pivot(index='town_id',columns='key',values='votes').loc[town.index,keys]
        denom = raw.sum(axis=1)
        assert raw.notna().all().all() and (denom>0).all()
        assert (denom == h.groupby('town_id').named.first()).all()
        s = 100*raw.to_numpy()/denom.to_numpy()[:,None]
        seats = None
        if eid in [YEARS[2020],YEARS[2026]]:
            seats = town[['home0' if eid==YEARS[2020] else 'home1','markey']].to_numpy()
        races.append(Race(eid, meta.date, meta.office, list(r.choice), s, denom.to_numpy(),
                          meta.stage=='Democratic Primary',seats))
    assert sum(r.regular for r in races) == 27
    def markey(y):
        race = next(r for r in races if r.eid == YEARS[y])
        return race.y[:,race.candidates.index('Edward J. Markey')],race.w
    p20,w20 = markey(2020)
    p26,w26 = markey(2026)
    town['markey20'],town['markey26'] = p20,p26
    town['swing'] = p26-p20
    np.testing.assert_allclose(town.swing,districts.set_index('town_id').loc[town.index,'change'],atol=1e-6)
    races.append(Race(SWING,'2026-09-01','2020–26 change',['Markey swing'],
                      town.swing.to_numpy()[:,None], np.sqrt(w20*w26),False,
                      town[['home0','home1','markey']].to_numpy()))
    return town,issues,races


def zscore(x, weights):
    # Weights of zero exclude held-out counties from every estimated transform.
    m = weights @ x
    s = np.sqrt(weights @ ((x-m)**2))
    if np.any(s <= 1e-10):
        raise ValueError('Constant issue')
    return (x-m)/s


def features(q, spec, w):
    e,c = spec
    x = zscore(q.loc[:,list(e+c)].to_numpy(), w)
    ne = len(e)
    a = zscore(x[:,:ne].mean(axis=1),w)
    b = zscore(x[:,ne:].mean(axis=1),w)
    common = zscore(a+b,w)
    contrast = zscore(a-b,w)
    cov = (x.T*w)@x
    d,vec = np.linalg.eigh(cov)
    load = vec[:,::-1].copy()
    if load[:,0].sum()<0:
        load[:,0] *= -1
    if load[:ne,1].mean()<load[ne:,1].mean():
        load[:,1] *= -1
    pc = x @ load[:,:2]
    return dict(economic=a,civil=b,common=common,contrast=contrast,
                pc1=pc[:,0],pc2=pc[:,1],cov=cov,load=load,variance=d[::-1]/len(d))


def fit(x,y,w):
    root = np.sqrt(w)[:,None]
    return np.linalg.lstsq(x*root,y*root,rcond=None)[0]


def designs(f,controls,short):
    both = [f['common'],f['contrast']]
    def add(*cols):
        return np.column_stack([controls,*cols])
    result = {'one':add(both[0]), 'two':add(*both)}
    if not short:
        result.update(base=controls,curved=add(both[0],both[0]**2),
                      pc1=add(f['pc1']),pc12=add(f['pc1'],f['pc2']),
                      economic=add(f['economic']),civil=add(f['civil']))
    return result


def common_direction(train,races,f,w):
    """A predictive single axis shared across races, fitted only on training towns.

    The two predictors are orthonormal under adult weights. The leading left
    singular vector maximizes explained variation across all named shares.
    """
    xx = np.column_stack([f['common'],f['contrast']])
    blocks = []
    for r in races:
        if r.regular:
            y = r.y-(w @ r.y)
            blocks.append(y/np.sqrt(w @ (y**2).sum(axis=1)))
    cross = (xx[train].T*w[train]) @ np.column_stack(blocks)[train]
    direction = np.linalg.svd(cross,full_matrices=False)[0][:,0]
    return xx@direction


def error_per_town(resid):
    # Equivalent to one candidate's squared point error in a two-way race.
    return (resid**2).sum(axis=1)/min(2,resid.shape[1])


def loss(y,guess,w):
    return np.sqrt(np.average(error_per_town(y-guess),weights=w))


def controls_for(t,r,adjustment):
    cols = [np.ones(len(t))]
    if adjustment in ('education','context','full'):
        cols += [t.ba00,t.density_log]
    if adjustment in ('context','full'):
        cols += [t.pres16,t.ba19,t.income19,t.mfg00]
    if adjustment in ('districts','full') and r.district is not None:
        cols.extend(r.district.T)
    return np.column_stack(cols)


def cv(t,q,races,spec,tag,*,adjust='none',sample=None,equal=False,short=False,
       held_out=None,details=None):
    """Fit separate vote-share equations for each contest. Never split a county."""
    valid = np.ones(len(t),bool) if sample is None else np.asarray(sample,bool)
    county = t.county_name.to_numpy()
    test_set = valid if held_out is None else valid & np.isin(county,held_out)
    folds = [test_set] if held_out is not None else [test_set & (county==c) for c in np.unique(county[test_set])]
    assert np.array_equal(np.sum(folds,axis=0),test_set)
    pred = {r.eid:{} for r in races}
    ctrls = {r.eid:controls_for(t,r,adjust) for r in races}
    obs = {r.eid:(np.ones(len(t)) if equal else r.w) for r in races}
    for test in folds:
        train = valid & ~test
        ref = train * (np.ones(len(t)) if equal else t.adult00.to_numpy(float))
        ref /= ref.sum()
        f = features(q,spec,ref)
        learn = None
        if not short and sum(r.regular for r in races)==27:
            learn = common_direction(train,races,f,ref)
        for r in races:
            ctl = ctrls[r.eid]
            variants = designs(f,ctl,short)
            if learn is not None:
                variants['learned_one'] = np.column_stack([ctl,learn])
            for key,xx in variants.items():
                if key not in pred[r.eid]:
                    pred[r.eid][key] = np.full_like(r.y,np.nan)
                co = fit(xx[train],r.y[train],obs[r.eid][train])
                pred[r.eid][key][test] = xx[test]@co
    rows = []
    for r in races:
        w = obs[r.eid][test_set]
        predictions = pred[r.eid]
        scores = {k:loss(r.y[test_set],p[test_set],w) for k,p in predictions.items()}
        assert np.isfinite(list(scores.values())).all()
        rows.append(dict(spec=tag,eid=r.eid,date=r.date,office=r.office,regular=r.regular,
                         n=test_set.sum(),**scores,gain=scores['one']-scores['two'],
                         reduction_pct=100*(1-scores['two']/scores['one'])))
        if details is not None:
            for j,c in enumerate(r.candidates):
                if r.eid in YEARS.values() and c!='Edward J. Markey':
                    continue
                if r.eid not in [*YEARS.values(),SWING,136227,126693]:
                    continue
                details.append(pd.DataFrame(dict(spec=tag,eid=r.eid,candidate=c,
                    town_id=t.index[test_set],actual=r.y[test_set,j],
                    one=predictions['one'][test_set,j],two=predictions['two'][test_set,j],
                    weight=w)))
    return rows


def issue_tests(t,q):
    # Predict each question with other questions. Exclude the target entirely.
    rows=[]
    for item in ECON+CIVIL:
        spec=tuple(tuple(v for v in group if v!=item) for group in PRIMARY_SET)
        assert item not in spec[0]+spec[1]
        fake=Race(item,'','',[],q[[item]].to_numpy(),t.adult00.to_numpy(),False)
        score=cv(t,q,[fake],spec,'other_items')[0]
        rows.append(dict(item=item,domain='economic' if item in ECON else 'civil',
                         **{k:score[k] for k in ('one','two','economic','civil','gain','reduction_pct')}))
    save(rows,BASE+'item_validation')


def coefficients(t,q,races):
    """Weighted associations and county-deletion sensitivity, standardized statewide."""
    rows=[]
    for name,spec in SETS.items():
        w=t.adult00.to_numpy(float)
        f=features(q,spec,w/w.sum())
        for r in races:
            for adjust in ['none','full']:
                X=designs(f,controls_for(t,r,adjust),True)['two']
                b=fit(X,r.y,r.w)
                co=[]
                for county in t.county_name.unique():
                    ix=t.county_name.to_numpy()!=county
                    co.append(fit(X[ix],r.y[ix],r.w[ix])[-1])
                co=np.array(co)
                for j,c in enumerate(r.candidates):
                    rows.append(dict(spec=name,adjust=adjust,eid=r.eid,candidate=c,office=r.office,
                                    date=r.date,common=b[-2,j],econ_minus_civil=b[-1,j],
                                    omit_min=co[:,j].min(),omit_max=co[:,j].max()))
    save(rows,BASE+'coefficients')


def diagnostics(t,q):
    ref=t.adult00.to_numpy(dtype=float,copy=True)
    ref/=ref.sum()
    records=[]; pcs=[]; scores=t[['town_name','county_name','ba00','markey20','markey26','swing']].copy()
    for name,spec in SETS.items():
        f=features(q,spec,ref)
        e,c=spec
        grouped=[[],[],[]]
        for i,j in combinations(range(len(e+c)),2):
            grouped[int(i>=len(e))+int(j>=len(e))].append(f['cov'][i,j])
        records.append(dict(spec=name,economic='|'.join(map(str,e)),civil='|'.join(map(str,c)),
                         domain_r=ref@(f['economic']*f['civil']),
                         economic_r=np.mean(grouped[0]) if grouped[0] else None,
                         across_r=np.mean(grouped[1]),civil_r=np.mean(grouped[2]) if grouped[2] else None,
                         pc1_pct=f['variance'][0]*100,pc2_pct=f['variance'][1]*100))
        for i,item in enumerate(e+c):
            pcs.append(dict(spec=name,item=item,domain='economic' if i<len(e) else 'civil',
                            pc1=f['load'][i,0],pc2=f['load'][i,1]))
        if name in ['modern','through_2018']:
            for var in ['economic','civil','common','contrast']:
                scores[name+'_'+var]=f[var]
    save(records,BASE+'structure')
    save(pcs,BASE+'loadings')
    save(scores.reset_index(),BASE+'town_scores')
    code=pd.read_csv(OUT/'policy/codebook.csv')
    code['item']=code.year*10+code.question_number
    included=set(v for e,c in SETS.values() for v in e+c)
    save(code.loc[code['item'].isin(included),['item','year','question_number','focus','yes_effect']],BASE+'items')


def profiles(t,q,races):
    """Classify places without using any candidate votes. Report pooled vote shares."""
    targets=[r for r in races if r.eid in [136227,139797,172905]]
    groups=[]; region=[]
    ref=t.adult00.to_numpy(dtype=float,copy=True)
    ref/=ref.sum()
    for name in ['modern','through_2018']:
        f=features(q,SETS[name],ref)
        areas={'Statewide':np.ones(len(t),bool),'Three counties':t.county_name.isin(TARGETS).to_numpy()}
        areas.update({c:t.county_name.eq(c).to_numpy() for c in TARGETS})
        for area,sel in areas.items():
            for i in (True,False):
                for j in (True,False):
                    ix=sel & ((f['economic']>=0)==i) & ((f['civil']>=0)==j)
                    if not ix.any():
                        continue
                    row=dict(spec=name,area=area,economic='higher' if i else 'lower',
                             civil='higher' if j else 'lower',towns=ix.sum(),
                             mean_ba00=np.average(t.ba00[ix],weights=ref[ix]))
                    for r in targets:
                        for candidate in ['Bernie Sanders','Elizabeth A. Warren','Edward J. Markey']:
                            if candidate not in r.candidates:
                                continue
                            label=candidate.split()[-1]+str(r.year)
                            local=r.y[ix,r.candidates.index(candidate)]
                            row[label]=np.average(local,weights=r.w[ix])
                            row['named_'+str(r.eid)]=r.w[ix].sum()
                    row['change']=row['Markey2026']-row['Markey2020']
                    groups.append(row)
            def wc(u,v):
                a=np.cov(u[sel],v[sel],aweights=ref[sel])
                return a[0,1]/np.sqrt(a[0,0]*a[1,1])
            region.append(dict(spec=name,area=area,n=sel.sum(),
                               r_contrast_ba=wc(f['contrast'],t.ba00.to_numpy()),
                               r_contrast_swing=wc(f['contrast'],t.swing.to_numpy()),
                               r_common_swing=wc(f['common'],t.swing.to_numpy())))
    save(groups,BASE+'profiles')
    save(region,BASE+'region_correlations')


def sensitivity_by_county(t,q,races):
    """Delete a county from both fitting and testing, then rerun all remaining folds."""
    rows=[]
    for county in sorted(t.county_name.unique()):
        for name,spec in [('modern',PRIMARY_SET),('through_2018',PRE2020)]:
            subset=races if name=='modern' else [r for r in races if r.eid==SWING]
            for adj in ['none','full']:
                scores=pd.DataFrame(cv(t,q,subset,spec,name,adjust=adj,
                                       sample=t.county_name!=county,short=True))
                for case,h in [('regular',scores[scores.regular]),('Markey swing',scores[scores.eid==SWING])]:
                    if not len(h):continue
                    rows.append(dict(omitted=county,case=case,spec=name,adjust=adj,
                                     one=h.one.mean(),two=h.two.mean(),gain=h.gain.mean()))
    save(rows,BASE+'county_deletion')


def regional_error(t,detail):
    z=detail[(detail.eid==SWING)&detail.spec.str.endswith('_hold_three')].join(t.county_name,on='town_id')
    result=[]
    for (spec,county),a in z.groupby(['spec','county_name']):
        row=dict(spec=spec,county=county,towns=len(a))
        for model in ['one','two']:
            row[model]=np.sqrt(np.average((a.actual-a[model])**2,weights=a.weight))
        row['gain']=row['one']-row['two']
        result.append(row)
    save(result,BASE+'regional_error')


def report(town,q,rows,detail):
    """The standalone interactive uses data only from this run."""
    folder=OUT/BASE
    town_scores=pd.read_csv(folder/'town_scores.csv').set_index('town_id')
    table=town_scores.join(q[list(dict.fromkeys(ECON+CIVIL+OLD_E+OLD_C))])
    table['adults']=town.adult00
    for label in ['modern','through_2018']:
        pred=detail[(detail.eid==SWING)&(detail.spec==label)].set_index('town_id')
        for col in ['one','two']:
            table[label+'_'+col]=pred[col]
        table['weight']=pred.weight
    assert len(table)==351 and not table.isna().any().any()
    def records(a):
        return json.loads(a.to_json(orient='records',double_precision=6))
    payload=dict(towns=records(table.reset_index()),
                 races=records(rows[rows.spec.isin(['modern','modern_education','modern_context',
                               'through_2018','strictly_prior','modern_full','through_2018_full'])]),
                 profiles=records(pd.read_csv(folder/'profiles.csv')))
    html=Path(__file__).with_name('dimensions_report.html').read_text()
    data=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    (folder/'index.html').write_text(html.replace('__PAYLOAD__',data))


def verify():
    """Recalculate principal results from the stored out-of-county predictions."""
    folder=OUT/BASE
    v=pd.read_csv(folder/'validation.csv')
    c=pd.read_csv(folder/'held_out.csv')
    m=v[(v.spec=='modern')&v.regular]
    assert len(m)==27 and m.date.nunique()==14
    prior=v[v.spec=='strictly_prior']
    assert len(prior)==11
    for r in prior.itertuples():
        assert max(int(k)//10 for k in r.items.split('|')) < int(r.date[:4])
    checks=0
    for (tag,eid),g in c[c.eid.isin([*YEARS.values(),SWING])].groupby(['spec','eid']):
        r=v.loc[(v.spec==tag)&(v.eid==eid)].iloc[0]
        assert len(g)==g.town_id.nunique()==r.n
        for col in ['one','two']:
            error=np.sqrt(np.average((g[col]-g.actual)**2,weights=g.weight))
            np.testing.assert_allclose(error,r[col],atol=1e-6)
            checks+=1
    p=pd.read_csv(folder/'profiles.csv')
    for label,g in p[p.area=='Statewide'].groupby('spec'):
        assert g.towns.sum()==351
        for year,eid in [(2020,139797),(2026,172905)]:
            observed=np.average(g['Markey'+str(year)],weights=g['named_'+str(eid)])
            raw=c[(c.spec==label)&(c.eid==eid)]
            np.testing.assert_allclose(observed,np.average(raw.actual,weights=raw.weight))
    assert len(pd.read_csv(folder/'alternative_splits.csv'))==15
    assert '__PAYLOAD__' not in (folder/'index.html').read_text()
    return checks


def main():
    town,q,races=load_data()
    swing=[r for r in races if r.eid in [SWING,YEARS[2020],YEARS[2026]]]
    modern=PRIMARY_SET
    diagnostics(town,q)
    issue_tests(town,q)
    coefficients(town,q,races)
    profiles(town,q,races)
    sensitivity_by_county(town,q,races)
    rows=[]; details=[]
    rows+=cv(town,q,races,modern,'modern',details=details)
    for k,spec in SETS.items():
        if k!='modern':
            rows+=cv(town,q,races,spec,k,short=True,details=details if k=='through_2018' else None)
    for adj in ['education','context','full']:
        rows+=cv(town,q,races,modern,'modern_'+adj,adjust=adj)
    rows+=cv(town,q,races,modern,'equal_towns',equal=True,short=True)
    rows+=cv(town,q,races,modern,'no_boston',sample=town.town_name.ne('Boston'),short=True)
    for key,spec in [('modern',modern),('through_2018',PRE2020)]:
        for label,eligible in [('outside_challengers', (town.home0+town.home1)==0),
                               ('outside_all', (town.home0+town.home1+town.markey)==0)]:
            rows+=cv(town,q,swing,spec,key+'_'+label,sample=eligible,short=True)
        for adj in ['districts','full']:
            if key=='modern' and adj=='full':
                continue
            rows+=cv(town,q,swing,spec,key+'_'+adj,adjust=adj)
        rows+=cv(town,q,swing,spec,key+'_hold_three',held_out=TARGETS,details=details,short=True)
    # Historical test. Require at least two items per domain, all from earlier elections.
    for r in races:
        if not r.regular:
            continue
        prior=tuple(tuple(v for v in sorted(set(x+y)) if v//10<r.year)
                    for x,y in zip(PRIMARY_SET, PRE2020))
        if min(map(len,prior))>=2:
            assert max(prior[0]+prior[1])//10<r.year
            result=cv(town,q,[r],prior,'strictly_prior')[0]
            result['items']='|'.join(map(str,prior[0]+prior[1]))
            rows.append(result)
    comparisons=pd.DataFrame(rows)
    assert not comparisons.duplicated(['spec','eid']).any()
    save(comparisons,BASE+'validation')
    detail=pd.concat(details,ignore_index=True)
    save(detail,BASE+'held_out')
    regional_error(town,detail)
    # Negative controls: compare every division of the same six items into groups of four and two.
    split_rows=[]
    for c in combinations(ECON+CIVIL,2):
        e=tuple(k for k in ECON+CIVIL if k not in c)
        alt=pd.DataFrame(cv(town,q,races,(e,c),'partition',short=True)).set_index('eid')
        split_rows.append(dict(pair='|'.join(map(str,c)),hypothesis=c==CIVIL,
                         mean_rmse=alt.loc[alt.regular,'two'].mean(),
                         date_rmse=alt.loc[alt.regular].groupby('date').two.mean().mean(),
                         markey20=alt.loc[139797,'two'],markey26=alt.loc[172905,'two'],
                         swing=alt.loc[SWING,'two']))
    save(split_rows,BASE+'alternative_splits')
    sensitivity=[]
    for item in ECON+CIVIL:
        spec=tuple(tuple(v for v in group if v!=item) for group in modern)
        sensitivity+=cv(town,q,races,spec,'omit_'+str(item),short=True)
    save(sensitivity,BASE+'drop_one_question')
    summary=[]
    for label,g in comparisons[comparisons.regular].groupby('spec'):
        if len(g)<2: continue
        for metric in ['base','one','curved','pc1','learned_one','economic','civil','pc12']:
            if g[metric].isna().any():continue
            b=g[metric].mean();d=g.two.mean()
            summary.append(dict(spec=label,benchmark=metric,n=len(g),dates=g.date.nunique(),mean_rmse=b,
                      mean_two=d,better=(g.two<g[metric]).sum(),reduction_pct=100*(1-d/b),
                      mean_gain=b-d,median_gain=(g[metric]-g.two).median(),
                      date_gain=(g[metric]-g.two).groupby(g.date).mean().mean(),
                      excluding_markey=(g[metric]-g.two)[~g.eid.isin(YEARS.values())].mean()))
    save(summary,BASE+'summary')
    report(town,q,comparisons,detail)
    print('Issue dimensions verified, including',verify(),'held-out error calculations.')


if __name__=='__main__':
    main()
