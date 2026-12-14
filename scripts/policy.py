"""Transparent policy coding and contextual reweighting, separate from voter attitudes."""
from itertools import combinations
import pandas as pd
import numpy as np
from study import read,save,corr,OUT

# Year / number, topic, response emphasized in comparisons, short description of YES.
CODE="""20001 institutions Y Implement new districts two years after census
20002 rights N Remove voting rights while incarcerated for a felony
20003 animals Y Ban dog racing with wagering
20004 taxes N Phase income tax rate down to 5%
20005 health Y Establish health council and health system requirements
20006 taxes N Allow toll tax credits
20007 taxes N Allow charitable giving deductions
20008 drugs Y Create a drug treatment fund and change forfeitures
20021 taxes N Eliminate state personal income tax
20022 education N Replace transitional bilingual instruction
20023 institutions Y Favor public campaign financing (advisory)
20061 alcohol Y Permit food stores to sell wine
20062 institutions Y Permit multiparty nominations
20063 labor Y Permit collective bargaining for family child care providers
20081 taxes N Phase out state personal income tax
20082 cannabis Y Decriminalize possession of small amounts
20083 animals Y Ban wagering on dog races
20101 taxes N Remove alcohol sales tax
20102 housing N Repeal affordable housing permitting law
20103 taxes N Cut sales tax to 3%
20121 consumer Y Require vehicle repair information access
20122 health Y Permit medical aid in dying
20123 cannabis Y Permit medical use
20141 taxes N Repeal fuel tax indexing
20142 environment Y Expand bottle deposits
20143 gaming Y Prohibit casino gaming
20144 labor Y Require earned sick time
20161 gaming Y Authorize another slots license
20162 education Y Expand charter authorizations
20163 animals Y Restrict farm animal confinement
20164 cannabis Y Legalize regulated adult sales
20181 health Y Set nurse staffing limits
20182 institutions Y Establish campaign finance amendment commission
20183 rights Y Keep public accommodation gender identity protections
20201 consumer Y Expand vehicle data access
20202 institutions Y Introduce ranked choice voting
20221 taxes Y Tax income above one million dollars at an additional 4%
20222 health Y Regulate dental plan spending and rates
20223 alcohol Y Change alcohol licensing limits and retail rules
20224 rights Y Retain standard license eligibility regardless of immigration status
20241 institutions Y Authorize audits of the Legislature
20242 education Y End MCAS graduation requirement
20243 labor Y Permit rideshare driver collective bargaining
20244 drugs Y Permit specified natural psychedelics
20245 labor Y Raise employer paid tipped wage to the general minimum
20261 institutions Y Extend public records access
20262 labor Y Allow public counsel employees to bargain
20263 institutions Y Establish an all-party primary
20264 institutions Y Introduce election day registration
20265 taxes N Change state revenue growth limit and refund excess
20266 environment Y Create Nature for All Fund
20267 housing Y Permit single-family homes on qualifying smaller lots
20268 cannabis N Repeal legal regulated adult retail sales
20269 regulation Y Retain the firearms law"""
# These short labels describe the legal change, not its ideological valence.
def residual(y,x,w):
    r=np.sqrt(w)
    return y-x@np.linalg.lstsq(x*r[:,None],y*r,rcond=None)[0]
def main():
    t=pd.read_csv(OUT/'municipal_panel.csv')
    i=read('ballot_questions/ballot_questions_index')
    q=read('ballot_questions/ballot_questions_municipal_wide')
    i=i[i.scope=='statewide'].copy()
    i['key']=i.year.astype(str)+i.question_number.astype(int).astype(str)
    code=pd.DataFrame([s.split(' ',3) for s in CODE.splitlines()],columns=['key','topic','focus','yes_effect'])
    i=i.merge(code,on='key',validate='1:1')
    assert len(i)==54
    i['direction']=np.where(i.topic.isin(['labor','rights','cannabis']),'defined within topic',
                           np.where(i.topic.eq('taxes'),'different instruments','descriptive only'))
    save(i[['year','question_number','question_id','topic','focus','direction','yes_effect','question','summary','all_checks_pass']],'policy/codebook')
    outcomes=[];town=[];pol={};pairs=[]
    for r in i.itertuples():
        z=q[q.question_id==r.question_id].copy().set_index('town_id').sort_index()
        assert len(z)==351
        y=100*(z.yes if r.focus=='Y' else z.no)/(z.yes+z.no)
        assert y.notna().all()
        town.append(pd.DataFrame(dict(town_id=z.index,question_id=r.question_id,year=r.year,number=r.question_number,
                    support=y,blank_pct=100*z.blanks/z.total_votes_cast,valid=z.yes+z.no)))
        for series in ['State','Presidential']:
            a=t[(t.year==r.year)&(t.series==series)].set_index('town_id').sort_index()
            if a.empty:continue
            w=(z.yes+z.no).values
            broad=np.array([np.ones(351),a.dem2,a.dem2**2]).T
            full=np.column_stack([broad,a.ba00,np.log2(a.density)])
            excess=100*(a.relative.values-1)
            e=residual(y.values,broad,w)
            u=residual(y.values,full,w)
            summary=dict(year=r.year,number=r.question_number,series=series,item=r.yes_effect,focus=r.focus,topic=r.topic,
                statewide=np.average(y,weights=w),blank_pct=100*z.blanks.sum()/z.total_votes_cast.sum(),
                primary=a.P@y/100,november=a.G@y/100,contrast=a.gap@y/100,all_voters=a.A@y/100,
                party_adjusted=corr(e,residual(excess,broad,w),w),full_adjusted=corr(u,residual(excess,full,w),w),
                education=corr(y,a.ba00,w),education_after_party=corr(e,residual(a.ba00.values,broad,w),w))
            for label,mask in [('ba1',a.education==1),('ba5',a.education==5),('industrial',a.industrial),('Boston',a.town_name=='Boston')]:
                summary[label]=np.average(y[mask],weights=w[mask])
            outcomes.append(summary)
            if series=='State':pol[r.key]=(y.values,w,e,u)
    for k,l in combinations(pol,2):
        y,w,e,u=pol[k];z,v,f,b=pol[l]
        root=np.sqrt(w*v)
        pairs.append(dict(first=k,second=l,raw=corr(y,z,root),after_partisanship=corr(e,f,root),full=corr(u,b,root)))
    # Compare candidate coalitions and issue maps with fixed year-2000 adult weights.
    c=pd.read_csv(OUT/'choices/town_votes.csv').pivot(index='town_id',columns='key',values='pct')
    w=t[t.date=='2000-03-07'].sort_values('town_id').adult00.values
    links=[]
    for k,(y,_,e,u) in pol.items():
        for key,v in c.items():
            links.append(dict(issue=k,candidate=key,raw=corr(y,v,w),issue_residualized=corr(e,v,w)))
    save(links,'policy/candidate_links')
    save(pairs,'policy/pairs')
    save(pd.concat(town),'policy/town_votes')
    save(outcomes,'policy/results')
if __name__=='__main__':main()
