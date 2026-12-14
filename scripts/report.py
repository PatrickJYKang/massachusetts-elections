"""Pack the 351-town geography and aggregate results into an offline HTML report."""
import json,math
from pathlib import Path
import geopandas as gp
import numpy as np
import pandas as pd
from study import OUT,PROCESSED

def read(name):
    return pd.read_csv(OUT/(name+'.csv'))

def polygons():
    g=gp.read_file(PROCESSED/'geography/ma_municipalities.geojson').to_crs(26986).set_index('town_id').sort_index()
    l,b,r,t=g.total_bounds
    scale=990/(r-l)
    def xy(point):
        x,y=point[:2]
        return [round((x-l)*scale+5,1),round((t-y)*scale+5,1)]
    def path(geom):
        parts=getattr(geom,'geoms',[geom])
        return ''.join('M'+' '.join('%g,%g'%tuple(xy(p)) for p in a.exterior.coords[:-1])+'Z' for a in parts if a.area>25000)
    return [dict(d=path(shape.simplify(120)),p=xy(shape.representative_point().coords[0])) for shape in g.geometry],round(10+(t-b)*scale)

def main():
    shapes,height=polygons()
    assert len(shapes)==351 and all(r['d'] for r in shapes)
    panel=read('municipal_panel').sort_values('town_id')
    frames=[]
    for date,a in panel.groupby('date'):
        cols=['P','G','A','d_ballots','dem2','registered','enrolled','per1000','d_ge']
        frames.append(dict(date=date,name=a.series.iloc[0],byTown=json.loads(a[cols].to_json(orient='values',double_precision=7))))
    series=read('geography/group_elections')
    group={}
    for dim,val,label in [('education','5','Highest college attainment'),('education','1','Lowest college attainment'),('industrial_group','Industrial cities','Ten industrial cities')]+[('region',j,j) for j in ['Boston','Boston metro excluding Boston','Other metro','Micropolitan','Outside NECTAs']]:
        a=series[(series.group_type==dim)&(series.group==val)].sort_values('date')
        group[label]=json.loads(a[['P','G','A','P_rep','G_rep','E']].to_json(orient='values',double_precision=6))
        assert list(a.date)==[e['date'] for e in frames]
    town=read('towns')
    entries=read('choices/candidates')
    pairs=read('choices/town_votes')
    q=read('policy/results').query("series=='State'").sort_values(['year','number'])
    policies=read('policy/town_votes')
    def values(df,k):
        assert len(df)==351
        return json.loads(df.sort_values('town_id')[k].to_json(orient='values',double_precision=4))
    maps={}
    for r in entries[entries.vote_pct>=5].sort_values(['year','office','name']).itertuples():
        key=f'{r.election_id} {r.name}'
        maps[f'{r.year} · {r.office} · {r.name}']=[round(r.vote_pct,4),values(pairs[pairs.key==key],'pct')]
    issues={}
    for r in q.itertuples():
        issues[f'{r.year} Q{r.number} · {r.item}']=[r.focus,round(r.statewide,5),values(policies[(policies.year==r.year)&(policies.number==r.number)],'support'),r.contrast]
    data=dict(shape=shapes,h=height,towns=town.town_name.tolist(),group=group,dates=frames,maps=maps,issues=issues,
              tv=read('geography/elections').sort_values('date').dissimilarity.round(3).tolist())
    html=Path(__file__).with_name('report.html').read_text().replace('__DATA__',json.dumps(data,allow_nan=False,separators=(',',':')).replace('</','<\\/'))
    (OUT/'index.html').write_text(html)
if __name__=='__main__':main()
