"""Offline regression coverage for the token-independent v2 upgrade."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.qa_v2 import create
from scripts.release_v2 import check_v2


class V2Tests(unittest.TestCase):
    def test_asset_manifest(self):
        from PIL import Image
        root = Path(__file__).resolve().parents[1] / 'v2/assets/numbered'
        self.assertEqual(check_v2(), 242)
        self.assertEqual(len(list(root.glob('*.webp'))), 200)
        for name in ('001', '030', '095', '167', '200'):
            with Image.open(root / (name + '.webp')) as flag:
                self.assertGreater(flag.n_frames, 1)
                self.assertEqual(flag.mode, 'RGBA')

    def test_usdt_precision_identity_and_staking_dedup(self):
        with tempfile.TemporaryDirectory() as directory:
            output = create(Path(directory) / 'qa')
            subprocess.run([sys.executable, '-c', '''
import json
from unittest.mock import patch
import assets, trades, supply
from scripts.project_runtime import check_identity
p=json.load(open('project.json'))
pool=next(k for k,v in trades.QUOTES.items() if v=='USDT')
event={'in_progress':False,'timestamp':1000,'lt':1,'actions':[{'type':'JettonSwap','status':'ok','base_transactions':['a'*64],'JettonSwap':{'dex':trades.POOLS[pool][0],'jetton_master_in':{'address':trades.USDT},'jetton_master_out':{'address':assets.MASTER_RAW},'amount_in':'1234567','amount_out':'2500000','user_wallet':{'address':'0:'+'a'*64}}}]}
row,=trades.swap_rows(event,pool)
assert row['quote']=='USDT' and row['quoteAmount']=='1.234567' and float(row['tokenAmount'])==2.5
event['actions'][0]['JettonSwap']['jetton_master_in']['address']='0:'+'b'*64
assert not list(trades.swap_rows(event,pool))
native=next(k for k,v in trades.QUOTES.items() if v=='TON' and trades.POOLS[k][0]=='dedust')
action=event['actions'][0]
action['JettonSwap']={'dex':'dedust','jetton_master_in':{'address':assets.MASTER_RAW},'amount_in':'2500000','ton_out':487778088,'user_wallet':{'address':'0:'+'a'*64}}
with patch.object(trades,'dedust_ton_swap',return_value=('214805092','c'*64)):
 row_native,=trades.swap_rows(event,native)
 assert row_native['ton']=='0.214805092' and row_native['quoteAmount']==row_native['ton'] and row_native['priceProof']=='c'*64
with patch.object(trades,'dedust_ton_swap',side_effect=ValueError('no proof')):
 try: list(trades.swap_rows(event,native))
 except ValueError: pass
 else: raise AssertionError('unverified summary credited as a pool price')
snap={'schema':1,'token':assets.MASTER,'trades':{'rows':[row]}}
check_identity(snap,p)
row['quote']='TON'
try: check_identity(snap,p)
except ValueError: pass
else: raise AssertionError('wrong quote accepted')
a={'asOf':1,'source':'JVault','principal':'2.5','positions':{'pool':'2.5'}}
b={'asOf':1,'source':'TON Raffles','principal':'2.5','positions':{'pool':'2.5'}}
with patch.object(supply,'jvault_staking',return_value=a),patch.object(supply,'raffles_staking',return_value=b):
 assert supply.staking(1)['principal']=='2.5'
'''], cwd=output, check=True)
