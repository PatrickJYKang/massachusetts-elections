"""Offline rebuild and consistency checks for the December 2026 research release."""
import argparse
import hashlib
import json
import numpy as np
import pandas as pd

import study
import geography
import choices
import policy
import surveys
import robustness
import report
import dimensions
import census_atlas

def verify():
    out=study.OUT
    checks={}
    def check(name,passed):
        if not passed:
            raise ValueError(f'Check failed: {name}')
        checks[name]=True
    def load(name):
        return pd.read_csv(out/(name+'.csv'))
    p=load('municipal_panel')
    check('23 dates x 351 towns',len(p)==8073 and p.groupby('date').town_id.nunique().eq(351).all())
    check('17 enrollment dates',p.registered.notna().sum()==17*351)
    check('both party series complete',p[['r_ballots','r_ge','d_ballots','d_ge']].notna().all().all())
    for pct,count in [('P','d_ballots'),('G','d_ge'),('A','all_ge'),('P_rep','r_ballots'),('G_rep','r_ge')]:
        check(pct+' reconstructed',np.allclose(p[pct],100*p[count]/p.groupby('date')[count].transform('sum')))
    check('five directly verified elections',p.d_direct.sum()==1755)
    check('two independent turnout proxies present',p.ge_source.nunique()==2)
    z=load('geography/group_periods')
    z=z[(z.series=='State')&(z.group_type=='education')&(z.group=='5')].set_index('period')
    check('town group reproduced',np.allclose(z.loc[['early','late'],'P'],[22.12947,27.21052],atol=.0001))
    check('municipal identity',np.allclose(p.A+p.tilt+p.gap,p.P))
    u=load('geography/weighting').query("group=='BA5' and selection=='contested'").set_index('period')
    check('competition sensitivity',np.isclose(u.at['late','equal_gap']-u.at['early','equal_gap'],.419292,atol=.0001))
    g=load('checks/precincts')
    check('eight matched precinct cycles',len(g)==8 and g.verified_towns.eq(351).all() and (g.precinct_dissimilarity>=g.town_dissimilarity).all())
    a=load('choices/markey')
    check('all Markey decompositions exact',np.allclose(a.within+a.composition,a.change))
    b=load('choices/markey_towns').query('start==2020 and end==2026')
    check('Markey counterfactual reconstructed',np.isclose(b.pct1@b.weight0/100,65.3148255))
    v=load('policy/results').query("series=='State'")
    check('54 questions fully covered',len(v)==54 and len(load('policy/town_votes'))==54*351)
    check('policy contrast',np.isclose(v.contrast.abs().mean(),.300696))
    s=load('survey/ideology')
    x=s[(s.group=='MA')&(s.party=='Democrats')&(s.method=='even years')]
    check('MA survey estimates',np.allclose(x.liberal,[61.13353,61.45217,70.00785],atol=.0001))
    check('CES categories',np.allclose(s[['very_lib','lib','moderate','cons','very_cons','unsure']].sum(axis=1),100))
    check('survey crosstabs',list(load('survey/umass').query("group=='Ideology Lib'").markey)==[66,71])
    m=load('models/participation')
    check('models fit',m.beta.notna().all() and set(m.series)=={'State','Presidential','All'})
    source=(out/'index.html').read_text()
    check('report payload', '__DATA__' not in source and len(source)>200000)
    status=load('checks/2026_refresh')
    check('fresh 2026 returns agree with snapshot',len(status)==56 and status.match.all())
    check('issue scores and 28 held-out error calculations',dimensions.verify()==28)
    check('Census atlas joins, counts and held-out predictions',census_atlas.verify()==19841)
    (out/'checks'/'tests.json').write_text(json.dumps(checks,indent=2)+'\n')
    dest=out/'checks'/'sha256.txt'
    with dest.open('w') as f:
        for path in sorted(out.rglob('*')):
            if path.is_file() and path.suffix in {'.csv','.json','.html'}:
                f.write(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+str(path.relative_to(out))+'\n')
    print(f'{len(checks)} checks passed',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='verify existing results without rebuilding')
    if not parser.parse_args().check:
        print('Election panel',flush=True)
        study.build()
        a=geography.read_panel()
        print('Geography and participation',flush=True)
        geography.aggregates(a)
        geography.models(a)
        for step in [choices.main,choices.precincts,policy.main,surveys.main,robustness.main,dimensions.main,census_atlas.main,report.main]:
            print(step.__module__,step.__name__,flush=True)
            step()
    verify()
