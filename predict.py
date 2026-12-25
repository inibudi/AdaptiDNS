"""Offline inference on preprocessed page text from a trusted training run."""
import argparse,json,pickle
from pathlib import Path
from train import sha,sklearn

from functools import lru_cache

@lru_cache(maxsize=2)
def load(d):
    sums={name:digest for digest,name in (line.split() for line in (d/'SHA256SUMS.txt').read_text().splitlines())}
    for name in ('Data_TFIDF.pkl','SVC_Calibrated.pkl','model_metadata.json'):
        if sha(d/name)!=sums[name]:
            raise ValueError(name)
    meta=json.loads((d/'model_metadata.json').read_text())
    if meta['sklearn']!=sklearn.__version__:
        raise ValueError('Versi sklearn berbeda')
    v=pickle.loads((d/'Data_TFIDF.pkl').read_bytes())
    m=pickle.loads((d/'SVC_Calibrated.pkl').read_bytes())
    return v,m

def predict(d,text,profile="moderate"):
    v,m=load(d)
    x=v.transform([text])
    if not x.nnz:
        return dict(label='unknown',candidate=False,confidence=None)
    p=m.predict_proba(x)[0]
    label=str(m.classes_[p.argmax()])
    threshold={'strict':.60,'moderate':.70,'lenient':.80,'monitor':2}[profile]
    return dict(label=label,confidence=float(p.max()),candidate=bool(label!='whitelist' and p.max()>=threshold))

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('text',type=Path)
    cli.add_argument('--model',type=Path,default=Path('model'))
    cli.add_argument('--profile',choices=['strict','moderate','lenient','monitor'],default='moderate')
    args=cli.parse_args()
    print(json.dumps(predict(args.model,args.text.read_text(encoding='utf8'),args.profile)))
