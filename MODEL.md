## Reproduksi

Letakkan dataset_scrap_2821.xlsx asli [Zenodo 21137056](https://zenodo.org/records/21137056) di akar, atau gunakan unduhan otomatis. Jalankan dengan interpreter .venv.

~~~sh
python train.py --out output/model
python predict.py pages/sample.invalid.txt --model output/model
~~~

Hasil di output/model dan output/model_bundle.zip. Pilih direktori baru setiap pengulangan. Alternatif melalui Actions → Train AdaptiDNS → Run workflow pada branch default atau unggah AdaptiDNS_Colab.ipynb ke Colab. Notebook mandiri hanya membutuhkan XLSX. Gunakan hanya pickle tepercaya. Restart worker setelah pergantian model karena ada cache.

## Validasi bab 4

Kolom contents dan category, 2.821 baris (903 judi, 224 penipuan, 469 porno, 1.225 whitelist). Satu teks kosong dipertahankan. Ada 55 vektor nol pada TF-IDF final. Evaluasi mengikuti estimasi classifier, sedangkan prediksi operasional menahan vektor nol sebagai unknown. TF-IDF unigram/bigram min_df 5 sublinear_tf L2 dengan 36.482 fitur. LinearSVC OvR C=1 squared_hinge dual. Fit TF-IDF hanya pada bagian latih setiap fold luar. Kalibrasi sigmoid ensemble pada matriks latih luar. Outer dan inner StratifiedKFold 5 shuffle seed 42. Pilihan inner shuffle ditentukan setelah membandingkan beberapa konfigurasi dengan angka disertasi sehingga hasil ini merupakan rekonstruksi, bukan validasi independen. Holdout sekunder 80/20 stratifikasi seed 42. Estimator akhir dilatih dengan seluruh data.

|Indikator|Acuan|Rekonstruksi|
|---|---:|---:|
|Akurasi OOF mentah|90,54%|90,54%|
|Macro precision ambang 0,70|92,27%|92,27%|
|Macro recall|78,62%|78,62%|
|Macro F1|83,01%|83,01%|
|Whitelist FPR|1,39%|1,39%|
|Precision penalti|98,71%|98,71%|
|Recall penalti|81,45%|81,45%|

1.300 positif benar, 17 positif palsu, 296 negatif palsu dan 1.208 negatif benar. Macro pada ambang menghitung abstain sebagai whitelist hanya untuk evaluasi. Runtime mempertahankan prediksi dan menahan tindakan. Lihat model/oof.csv, metrics.json, manifest dan SHA256SUMS.txt. SVC.pkl untuk audit, Data_TFIDF.pkl dan SVC_Calibrated.pkl untuk prediksi.

