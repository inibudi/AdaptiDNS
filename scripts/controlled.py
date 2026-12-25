"""Stratified sampling of calibrated OOF confidence for the controlled replay."""

import csv, numpy as np
from src.database import ROOT
from src.policy import LIMIT


def sample(rows):
    with (ROOT / "model/oof.csv").open() as f:
        pool = list(csv.DictReader(f))
    rng = np.random.default_rng(42)
    for label in sorted(LIMIT):
        group = [
            r
            for r in rows
            if (r.get("predicted_classification") or r["classification"]) == label
        ]
        scores = [x["confidence"] for x in pool if x["calibrated"] == label]
        if len(scores) < len(group):
            raise ValueError("Insufficient OOF pool for " + label)
        for r, confidence in zip(group, rng.choice(scores, len(group), replace=False)):
            r.update(confidence=confidence, svm_label=label, svm_confidence=confidence)
    return rows
