"""Read image coordinates for CAD reconstruction. Does not modify the input."""
from math import cos, sin, radians, hypot, isfinite
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps


def calibration(a, b, length, *, origin=(0, 0), angle=0):
    """Map two pixel centers a,b to origin and a vector of length at angle (CAD degrees)."""
    def pair(value):
        x, y = map(float, value)
        if not isfinite(x) or not isfinite(y):
            raise ValueError("Coordinates must be finite")
        return x, y

    a, b, origin = pair(a), pair(b), pair(origin)
    angle, length = float(angle), float(length)
    if not isfinite(angle):
        raise ValueError("Angle must be finite")
    dx, dy = b[0] - a[0], a[1] - b[1]
    size = hypot(dx, dy)
    if not isfinite(size) or size == 0 or not isfinite(length) or length <= 0:
        raise ValueError("Use distinct reference points and a positive real length")
    ref = complex(dx, dy)
    scale = length * complex(cos(radians(angle)), sin(radians(angle))) / ref

    def xy(point):
        point = pair(point)
        z = complex(point[0] - a[0], a[1] - point[1]) * scale
        return (origin[0] + z.real, origin[1] + z.imag)

    return xy


def check_span(xy, a, b, expected, *, tolerance):
    """Check a second dimension in model units using independent endpoints."""
    expected, tolerance = float(expected), float(tolerance)
    if not (isfinite(expected) and expected > 0 and isfinite(tolerance) and tolerance >= 0):
        raise ValueError("Check the expected length and absolute tolerance")
    x, y = xy(a)
    u, v = xy(b)
    measured = hypot(u-x, v-y)
    error = abs(measured - expected)
    if not isfinite(measured) or measured == 0 or error > tolerance:
        raise ValueError(f"Independent span {measured:g}, expected {expected:g} +/- {tolerance:g}")
    return dict(expected=expected, measured=measured, absolute_error=error, tolerance=tolerance)


def regions(path, *, light=False, threshold=None, min_area=10, simplify=1.0):
    """Get outlines of filled silhouettes and their holes, in EXIF-oriented pixels.

    The default foreground is dark. The tolerance is in pixels, area in px².
    Zero simplify keeps all direction changes. Parent -1 indicates an outer contour.
    """
    if min_area < 0 or simplify < 0 or (threshold is not None and not 0 <= threshold <= 255):
        raise ValueError("Invalid area, simplification tolerance or threshold")
    with Image.open(Path(path)) as source:
        rgba = ImageOps.exif_transpose(source).convert("RGBA")
        bg = Image.new("L", rgba.size, 0 if light else 255)
        bg.paste(rgba.convert("L"), mask=rgba.getchannel("A"))
        gray = np.asarray(bg)
    mode = cv2.THRESH_BINARY if light else cv2.THRESH_BINARY_INV
    if threshold is None:
        mode |= cv2.THRESH_OTSU
    _, mask = cv2.threshold(gray, threshold or 0, 255, mode)
    outlines, tree = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    result = []
    for i, curve in enumerate(outlines):
        area = cv2.contourArea(curve)
        if area < min_area:
            continue
        poly = cv2.approxPolyDP(curve, simplify, True).reshape((-1, 2))
        if len(poly) >= 3:
            result.append(dict(id=i, parent=int(tree[0, i, 3]), area=area,
                               points=[tuple(map(int, p)) for p in poly]))
    return result
