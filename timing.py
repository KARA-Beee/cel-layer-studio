"""The score and drawing APIs always use 30 fps coordinates."""

import argparse
import math
from fractions import Fraction


def rate(value):
    try:
        fps = Fraction(value).limit_denominator(1000000)
    except (ValueError, ZeroDivisionError):
        raise argparse.ArgumentTypeError("Expected a positive frame rate") from None
    if not 0 < fps.numerator <= 2147483647:
        raise argparse.ArgumentTypeError("Frame rate outside MP4 range")
    return fps


def clock(fps):
    """Return MP4 timescale and exact integer ticks per frame."""
    factor = min(512, 2147483647 // fps.numerator)
    return fps.numerator * factor, fps.denominator * factor


def frame_count(end, fps):
    return round(Fraction(int(end), 30) * fps)


def source_frame(n, fps):
    if fps == 30:
        return n
    return n * 30 * fps.denominator / fps.numerator


def segments(total, fps):
    """Balance parts across roughly 18 seconds each, without gaps."""
    count = min(total, math.ceil(total / fps / 18))
    return [range(i * total // count, (i + 1) * total // count) for i in range(count)]
