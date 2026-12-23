"""Use the approved 38 mm rig unchanged. Only the sensor's framing is offset."""
from camera_v5 import F, FP, A, landmarks, hull, pose, spline, unit, project as previous
import numpy as np

def ramp(n, lo, hi):
    t=min(1.,max(0.,(n-lo)/(hi-lo)))
    return t**3*(10+t*(-15+6*t))

def shift(n):
    # Sensor offsets expressed as movement of the image in delivery pixels.
    # The left top corner of the enclosure must miss the reserved logo rectangle.
    y=-6.-36.*(ramp(n,8,31)-ramp(n,84,128))
    x=156.*ramp(n,33,69)-54.*ramp(n,77,103)-102.*ramp(n,106,131)
    return np.array([x,y])

def project(n, p):
    return previous(n,p)+shift(n)
