"""Generate a synthetic, offline-only v2 QA project (never publish it)."""
import argparse
import base64
import binascii
import json
import tempfile
import time
from pathlib import Path
from scripts.scaffold_observatory import scaffold
from scripts.release_v2 import USDT_MASTER


def friendly(seed):
    body=bytes([0x11,0])+bytes([seed])*32
    return base64.urlsafe_b64encode(body+binascii.crc_hqx(body,0).to_bytes(2,'big')).decode()


def create(output):
    master, native, stable = friendly(23),friendly(38),friendly(39)
    cfg={'slug':'qa-token','name':'QA Synthetic','symbol':'QATEST','master':master,'decimals':6,
         'github':{'owner':'ExampleOrg','repo':'QASynthetic'},'primary_pool':stable,
         'pools':[{'address':native,'dex':'dedust','quote':'TON'},
                  {'address':stable,'dex':'stonfi','quote':'USDT','quote_master':USDT_MASTER,'quote_decimals':6}],
         'links':{'telegram':'https://t.me/example_project','website':'https://example.org/'},
         'logo_file':'logo.webp','logo_origin':'token_metadata','logo_source':'https://example.org/qa.webp','flag_catalog_key':'030'}
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        from PIL import Image,ImageDraw
        im=Image.new('RGBA',(100,100),'#244d73');ImageDraw.Draw(im).text((18,40),'QA ONLY',fill='white');im.save(root/'logo.webp','WEBP')
        (root/'project.json').write_text(json.dumps(cfg));scaffold(root/'project.json',output)
    now=int(time.time());holders=[]
    for i in range(1,22):
        amount=10000-i*10
        holders.append({'wallet':f'0:{i:064x}','tokenAmount':str(amount),'share':amount/10000,'name':None})
    rows=[]
    for i,(ago,amount,quote,pool) in enumerate([(90000,'8','USDT',stable),(300,'10','USDT',stable),(200,'3','TON',native)],1):
        row={'kind':'buy' if i%2 else 'sell','time':now-ago,'tx':f'{i:064x}','lt':str(i),'wallet':holders[i]['wallet'],'tokenAmount':'1000','quote':quote,'quoteAmount':amount,'pool':pool,'dex':'STON.fi' if quote=='USDT' else 'DeDust'}
        if quote=='TON':row['ton']=amount
        rows.append(row)
    p=json.loads((output/'project.json').read_text());snap={'schema':1,'token':master,'updated':now,'errors':[],
        'engineVersion':'2.0.0','methodology':p['methodology'],'holders':{'asOf':now,'totalSupply':'1000000','holderCount':len(holders),'holders':holders},
        'trades':{'asOf':now,'since':now-100000,'rows':list(reversed(rows))},'burns':{'asOf':now,'since':now-100000,'rows':[]},'rates':{'asOf':now,'rows':[[now-100000,1],[now-1000,2]]},
        'pools':{'asOf':now,'rows':[{'address':stable,'token':USDT_MASTER,'symbol':'USDT','dex':'STON.fi','liquidityUsd':2000,'asOf':now,'source':'QA fixture','reserves':[{'symbol':'QATEST','amount':100000},{'symbol':'USDT','amount':1000}]}], 'venues':{'Moon.cx':{'asOf':now,'complete':True}}},
        'staking':{'asOf':now,'principal':'13771.7','source':'JVault','sources':{'JVault':{'principal':'13771.7','asOf':now}}},'vesting':{'asOf':now,'reserved':'0','source':'TON Raffles'}}
    (output/'data/snapshot.json').write_text(json.dumps(snap));return output


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output',type=Path);args=parser.parse_args();create(args.output)
