"""
Statistical disclosure control helpers, following OpenSAFELY guidance:
    1. Redact any count <= 7
    2. Round remaining counts to the nearest 5
    3. Derive percentages ONLY from the controlled counts
https://docs.opensafely.org/sdc/

Every number written to a moderately_sensitive output (tables AND figures)
must go through these functions first.
"""

import numpy as np
import pandas as pd

REDACTION_THRESHOLD = 7
ROUNDING_BASE = 5


def redact_and_round(counts):
    """
    Redact counts <= 7 (set to NaN), then round the rest to the nearest 5.
    Works on a scalar, a Series or a DataFrame of counts.
    """
    counts = pd.to_numeric(counts, errors="coerce") if not np.isscalar(counts) else counts
    if np.isscalar(counts):
        if pd.isna(counts) or counts <= REDACTION_THRESHOLD:
            return np.nan
        return int(ROUNDING_BASE * round(counts / ROUNDING_BASE))
    redacted = counts.where(counts > REDACTION_THRESHOLD)
    return (ROUNDING_BASE * (redacted / ROUNDING_BASE).round()).astype("Int64")


def controlled_proportion(numerator, denominator, apply=True):
    """
    Disclosure-controlled numerator, denominator and percentage.

    With apply=False, raw counts and percentages are returned unchanged. Use
    this ONLY for outputs viewed inside the secure environment, never released.

    Applies redact-then-round to both counts. As a protection against
    secondary disclosure, the numerator is also redacted when its complement
    (denominator - numerator) is <= 7, since "almost everyone" would otherwise
    reveal a small group. Percentages are calculated from the rounded counts.
    """
    numerator = pd.Series(numerator, dtype="float")
    denominator = pd.Series(denominator, dtype="float")

    if not apply:
        pct = (numerator / denominator * 100).round(1)
        return numerator.astype("Int64"), denominator.astype("Int64"), pct

    complement_small = (denominator - numerator) <= REDACTION_THRESHOLD

    n = redact_and_round(numerator)
    n = n.mask(complement_small & (numerator > 0))
    d = redact_and_round(denominator)
    # Whole row is redacted if the denominator is
    n = n.mask(d.isna())

    pct = (n.astype("float") / d.astype("float") * 100).round(1)
    return n, d, pct
