"""Batch orchestration on runner. No credentials or production access."""
import argparse, subprocess,sys
from pathlib import Path
from catalog import catalog
from check_output import check
p=argparse.ArgumentParser();p.add_argument('--batch',default='pilot');p.add_argument('--render',action='store_true');p.add_argument('--blender',default='blender');p.add_argument('--output',default='output');p.add_argument('--model',default='iphone-17-pro-max',choices=list(catalog()));a=p.parse_args()
keys=list(catalog()); chosen=[a.model] if a.batch=='pilot' else keys[int(a.batch)*7:int(a.batch)*7+7]
assert chosen
for key in chosen:
    root=Path(a.output).resolve()/key;root.mkdir(parents=True,exist_ok=True)
    cmd=[a.blender,'--background','--factory-startup','--threads','4','--python-exit-code','1','--python',str(Path(__file__).with_name('build_phone.py')),'--','--model',key,'--out',str(root),'--samples','32','--resolution-percent','75']
    if a.render:cmd+=['--render']
    subprocess.run(cmd,check=True,timeout=480)
    check(root,key,a.render)
