"""Shared arithmetic of the existing EkoH multidimensional scorer."""
from decimal import Decimal

AXES = ('quality', 'expertise', 'frequency')


def combine_normalized_axes(normalized, axis_weights):
    """Inputs already normalized by the calling policy; no persistence."""
    return sum(axis_weights[axis] * normalized[axis] for axis in AXES).quantize(Decimal('0.0001'))
