"""Only aggregate estimates leave the analysis. CES pre-election weights, equal year weights."""
from common import RAW
from study import save
import numpy as np
import pandas as pd
import pdfplumber,re

def estimate(a,weight,keys):
    w=weight.to_numpy()
    w=w/w.sum()
    out=dict(n=len(a),years=a.year.nunique(),neff=1/(w@w))
    for k in keys:
        y=a[k].to_numpy(dtype=float)*100
        mean=w@y
        out[k]=mean
        # Linearization conditional on observed weights, centering in each year's sample.
        residual=y-pd.Series(y).groupby(a.year.to_numpy()).transform(lambda s:np.average(s,weights=w[s.index])).to_numpy()
        se=np.sqrt(((residual*w)**2).sum()*len(w)/(len(w)-1))
        out[k+'_se']=se
    return out

def poll():
    # Use the first clearly identified with-leaners table for each August poll.
    values=[]
    for y in [2020,2026]:
        with pdfplumber.open(RAW/'umass'/f'{y}.pdf') as pdf:
            for page in pdf.pages:
                text=page.extract_text()
                if 'WITH LEANERS' in text and 'Markey' in text and 'Ideology' in text:
                    for line in text.splitlines():
                        hit=re.findall(r'(\d+)%',line)
                        if len(hit)==4:
                            label=line.split(hit[0]+'%')[0].strip()
                            values.append(dict(year=y,page=page.page_number,group=label,markey=int(hit[0]),challenger=int(hit[1])))
                    break
    assert len(values)>=34
    save(values,'survey/umass')
def main():
    cols='year case_id st weight pid3 pid3_leaner ideo5 educ age vv_turnout_pvm vv_party_prm'.split()
    raw=pd.read_feather(RAW/'ces/cumulative_2006-2025.feather',columns=cols)
    assert raw.year.min()==2006 and raw.year.max()==2025 and raw.pid3.eq(1).sum()==263151
    issues=['abortion_always','enviro_renewable','immig_legalize','spending_education','spending_healthcare']
    policy=pd.read_csv(RAW/'ces/policy.tab',sep='\t',usecols=['year','case_id']+issues)
    assert (policy.loc[policy.year==2014,'abortion_always']==1).sum()==33283
    d=raw.merge(policy,on=['year','case_id'],how='left',validate='1:1',indicator=True)
    save(d.groupby(['year','_merge'],observed=True).size().reset_index(name='n'),'checks/policy_merge')
    a=d[(d.weight>0)&d.ideo5.notna()&d.st.notna()].copy()
    levels={'Very Liberal':'very_lib','Liberal':'lib','Moderate':'moderate','Conservative':'cons','Very Conservative':'very_cons','Not Sure':'unsure'}
    for label,name in levels.items():a[name]=a.ideo5.eq(label)
    a['liberal']=a.very_lib|a.lib
    a['degree']=a.educ>=5
    a['older']=a.age>=65
    a['cell']=np.select([a.age<35,a.age<55],[0,1],2)*2+a.degree.astype(int)
    keys=['liberal']+list(levels.values())+['degree','older']
    ma=a.st=='MA'
    ne=a.st.isin(['NH','RI','VT','CT','ME'])
    periods=[('2006-12',2006,2012),('2014-18',2014,2018),('2020-24',2020,2024)]
    dest=[]; comparisons=[];pol=[]
    def yearweights(g):
        return g.weight/g.groupby('year').weight.transform('sum')
    for party,k in [('Democrats','pid3'),('With leaners','pid3_leaner')]:
        ref=a[ma & (a[k]==1)&a.year.between(2006,2012)&(a.year%2==0)&a.educ.notna()]
        target=yearweights(ref).groupby(ref.cell).sum()/ref.year.nunique()
        for group,flag in [('MA',ma),('Other NE',ne),('Other US',~ma),('MA other identifiers',ma),
                           ('MA primary participants',ma & (a.vv_turnout_pvm=='Voted'))]:
            if group=='MA other identifiers' and k!='pid3':continue
            mask=(a[k]!=1)&a[k].notna() if group=='MA other identifiers' else (a[k]==1)
            sub=a[flag&mask]
            for y,g in sub.groupby('year'):
                dest.append(dict(party=party,group=group,period=str(y),method='annual',**estimate(g,g.weight,keys)))
            for period,start,end in periods:
                for method in ['even years','standardized','all years']:
                    g=sub[sub.year.between(start,end)]
                    if method!='all years':g=g[g.year%2==0]
                    if method=='standardized':g=g[g.educ.notna()]
                    if len(g)<60:continue
                    w=yearweights(g)
                    if method=='standardized':
                        assert g.cell.nunique()==6
                        w=w*g.cell.map(target)/w.groupby(g.cell).transform('sum')
                    dest.append(dict(party=party,group=group,period=period,method=method,**estimate(g,w,keys)))
            if group in ['MA','Other US','Other NE'] and party=='Democrats':
                for item in issues:
                    for y,g in sub[sub[item].notna()&(sub.year%2==0)].groupby('year'):
                        g=g.assign(favor=g[item].isin([1,2] if item.startswith('spending') else [1]))
                        pol.append(dict(group=group,item=item,year=y,**estimate(g,g.weight,['favor','liberal'])))
    save(pol,'survey/repeated_issues')
    res=pd.DataFrame(dest)
    res['low95']=res.liberal-1.96*res.liberal_se
    res['high95']=res.liberal+1.96*res.liberal_se
    save(res,'survey/ideology')
    for (party,method),z in res[res.method!='annual'].groupby(['party','method']):
        def delta(name):
            b=z[z.group==name].set_index('period')
            return b.loc['2020-24','liberal']-b.loc['2006-12','liberal'], (b.loc[['2006-12','2020-24'],'liberal_se']**2).sum()
        md,mv=delta('MA')
        for group in ['Other NE','Other US']:
            dx,v=delta(group)
            se=np.sqrt(mv+v)
            comparisons.append(dict(party=party,method=method,group=group,ma_change=md,other_change=dx,
                   difference=md-dx,low95=md-dx-1.96*se,high95=md-dx+1.96*se))
    save(comparisons,'survey/contrasts')
    poll()

if __name__=='__main__':main()
