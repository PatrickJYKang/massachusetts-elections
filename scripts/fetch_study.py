"""Optional network step. Cache public survey data and check 2026 municipal files."""
import hashlib
import csv
from datetime import date
from common import ROOT, RAW, PROCESSED, download, sha256, SESSION
import time

def main():
    for id, name, md5 in [(14076522,'cumulative_2006-2025.feather','f6dc08617b87949433dea7e74a251ef9'),
                          (14076560,'guide_cumulative_2006-2025.pdf','526b30decd01a4edfed88640b2c80f65')]:
        p=download(f'https://dataverse.harvard.edu/api/access/datafile/{id}',RAW/'ces'/name,'ces',timeout=200,retries=2)
        if p:
            assert hashlib.md5(p.read_bytes()).hexdigest()==md5
            print(name,'verified',flush=True)
    for id, name in [(6898233,'policy.tab'),(6898232,'policy.pdf')]:
        download(f'https://dataverse.harvard.edu/api/access/datafile/{id}',RAW/'ces'/name,'ces',retries=2)
    for y,url in [(2020,'https://www.umass.edu/poll/media/287/download'),
                  (2026,'https://www.umass.edu/poll/sites/default/files/2026-08/MarkeyMoultonCrosstabsAug2026MassPoll_0.pdf')]:
        download(url,RAW/'umass'/f'{y}.pdf','umass')
    if (ROOT/'analysis'/'checks'/'2026_refresh.csv').exists() and '--refresh' not in __import__('sys').argv:
        return
    folder=ROOT/'analysis'/'checks'
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/'2026_refresh.csv').open('w') as out:
        w=csv.writer(out)
        w.writerow(['date','path','source_url','stored_sha256','fresh_sha256','match'])
        for topic,sub,idx,key in [('elections','','elections_index','election_id'),('ballot_questions','ballot_questions/','ballot_questions_index','question_id')]:
            for r in csv.DictReader(open(PROCESSED/topic/(idx+'.csv'))):
                if r['year']!='2026' or r.get('scope','statewide')!='statewide':continue
                name=r[key]
                url=f'https://electionstats.state.ma.us/{topic}/download/{name}/precincts_include:0/'
                ref=RAW/'electionstats'/sub/'municipal'/(name+'.csv')
                check=sha256(ref)
                try:
                    response=SESSION.get(url,timeout=15)
                    response.raise_for_status()
                    live=hashlib.sha256(response.content).hexdigest()
                except Exception as exc:
                    live=str(exc)
                w.writerow([date.today(),ref.relative_to(ROOT),url,check,live,check==live])
                out.flush()
                time.sleep(.3)
if __name__=='__main__':main()
