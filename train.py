"""Rebuild the text classifier from the archived, preprocessed corpus."""
import argparse, hashlib, json, pickle, shutil, tempfile
from pathlib import Path
from collections import Counter
from urllib.request import urlopen
import numpy as np
import sklearn
from openpyxl import load_workbook
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.metrics import classification_report

URL = 'https://zenodo.org/records/21137056/files/dataset_scrap_2821.xlsx?download=1'
MD5 = '4bcea4dd36d93bed0092937f55efbb8e'
COUNTS = dict(judi=903, penipuan=224, porno=469, whitelist=1225)
LABELS = {**dict(zip(COUNTS, COUNTS)), 'gambling':'judi','phishing':'penipuan',
          'adult':'porno','porn':'porno','pornography':'porno','pornografi':'porno',
          'perjudian':'judi','white list':'whitelist'}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def corpus(path):
    if not path.exists():
        with urlopen(URL, timeout=90) as response:
            data = response.read()
        if hashlib.md5(data).hexdigest() != MD5:
            raise ValueError('Unduhan berbeda dari arsip Zenodo v1')
        path.write_bytes(data)
    if hashlib.md5(path.read_bytes()).hexdigest() != MD5:
        raise ValueError('Gunakan XLSX asli Zenodo tanpa menyimpan ulang')
    book = load_workbook(path, read_only=True, data_only=True)
    rows = book.active.values
    header = [str(c).strip().lower() for c in next(rows)]
    a,b = header.index('contents'),header.index('category')
    texts, labels = [], []
    for row in rows:
        if not any(row):
            continue
        labels.append(LABELS[str(row[b]).strip().lower()])
        texts.append(str(row[a] or '').strip())
    book.close()
    if Counter(labels) != COUNTS:
        raise ValueError(Counter(labels))
    return np.array(texts), np.array(labels)

def vectorizer():
    return TfidfVectorizer(ngram_range=(1,2), min_df=5, sublinear_tf=True,
                           norm='l2', lowercase=True)

def svm():
    return LinearSVC(C=1., dual=True, loss='squared_hinge', random_state=42,
                     multi_class='ovr', max_iter=10000)

def calibrated():
    return CalibratedClassifierCV(svm(), method='sigmoid', cv=StratifiedKFold(5,shuffle=True,random_state=42), ensemble=True)

def report(y, pred):
    return classification_report(y, pred, output_dict=True, zero_division=0)

def train(x,y,out,source):
    if out.exists():
        raise FileExistsError('Pilih --out baru agar hasil lama tetap aman')
    out.parent.mkdir(parents=True,exist_ok=True)
    idx=np.arange(len(y))
    raw, pred, confidence = y.copy(),y.copy(),np.zeros(len(y))
    folds=StratifiedKFold(5,shuffle=True,random_state=42)
    for i,(tr,te) in enumerate(folds.split(idx,y),1):
        print('Fold',i,flush=True)
        v=vectorizer()
        a,b=v.fit_transform(x[tr]),v.transform(x[te])
        raw[te]=svm().fit(a,y[tr]).predict(b)
        m=calibrated().fit(a,y[tr])
        p=m.predict_proba(b)
        pred[te],confidence[te]=m.classes_[p.argmax(1)],p.max(1)
    tr,te=train_test_split(idx,test_size=.2,stratify=y,random_state=42)
    v=vectorizer()
    h=svm().fit(v.fit_transform(x[tr]),y[tr])
    metrics=dict(raw_oof=report(y,raw),calibrated_oof=report(y,pred),
                 raw_holdout=report(y[te],h.predict(v.transform(x[te]))),thresholds={})
    neg=y!='whitelist'
    for t in range(50,91,5):
        gated=np.where(confidence>=t/100,pred,"whitelist")
        mask=(pred!='whitelist') & (confidence>=t/100)
        tp=int((mask & neg).sum())
        metrics['thresholds'][str(t/100)]=dict(macro_if_abstain_as_whitelist=report(y,gated)["macro avg"],events=int(mask.sum()),
            penalty_precision=tp/int(mask.sum()) if mask.any() else None,
            penalty_recall=tp/int(neg.sum()),whitelist_fpr=float(mask[~neg].mean()))
    v=vectorizer()
    X=v.fit_transform(x)
    metrics["confusion_labels"]=sorted(set(y))
    from sklearn.metrics import confusion_matrix
    metrics["raw_confusion"]=confusion_matrix(y,raw).tolist()
    metadata=dict(source=source, sklearn=sklearn.__version__,numpy=np.__version__,
        classes=sorted(set(y)),samples=len(y),features=X.shape[1],empty=int((x=='').sum()),
        zero_vectors=int((X.getnnz(axis=1)==0).sum()),threshold=.70,
        matches_reference_dimensions=X.shape==(2821,36482))
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        d=Path(tmp)
        for name,obj in [('Data_TFIDF',v),('SVC',svm().fit(X,y)),
                         ('SVC_Calibrated',calibrated().fit(X,y))]:
            (d/(name+'.pkl')).write_bytes(pickle.dumps(obj,protocol=4))
        for name,obj in [('model_metadata',metadata),('metrics',metrics),
                         ('final_training_manifest',dict(metadata,counts=dict(Counter(y)),
                          trainer_sha256=sha(Path(__file__)),params=v.get_params() | {'dtype':'float64'}))]:
            (d/(name+'.json')).write_text(json.dumps(obj,indent=2),encoding='utf8')
        np.savetxt(d/"oof.csv",np.column_stack((idx+2,y,raw,pred,confidence)),fmt="%s",delimiter=",",header="excel_row,true,raw,calibrated,confidence",comments="")
        (d/'SHA256SUMS.txt').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(d.iterdir())))
        d.rename(out)
    shutil.make_archive(str(out.resolve())+'_bundle','zip',out.parent,out.name)
    print(metadata,'OOF accuracy',metrics['raw_oof']['accuracy'])

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data',type=Path,default=Path('dataset_scrap_2821.xlsx'))
    cli.add_argument('--out',type=Path,default=Path('model'))
    args=cli.parse_args()
    train(*corpus(args.data),args.out,'Zenodo 21137056 SHA256 '+sha(args.data))
