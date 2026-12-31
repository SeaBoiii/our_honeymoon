"""Package the Blender atlas plates and derive the paper contours from the LINZ grid."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

root = Path(__file__).resolve().parents[2]
art = root/'atlas'
for name in ('valley','chapel','cruise','helicopter'):
    plate = root/'map3d/preview/plates'/(name+'.png')
    Image.open(plate).save(art/(name+'.webp'), quality=90, method=4)

for name, source in [('suv','touring-suv'),('merino','merino')]:
    image=Image.open(root/'map3d/preview/plates'/(source+'.png')).convert('RGBA')
    image.thumbnail((720,560));image.save(art/(name+'.webp'),quality=88,method=6)

dem = json.loads((root/'map3d/blender/data/dem_grid.json').read_text(encoding='utf8'))
grid = np.array(dem['elev'], dtype=float).reshape(dem['nlat'], dem['nlon'])
# One wide patch of the Southern Alps, north-up, so the texture never has to repeat.
row = round((-43.75-dem['lat0'])/dem['dlat'])
col = round((170.0-dem['lon0'])/dem['dlon'])
patch = grid[row-17:row+18, col-27:col+28][::-1]
# Unsampled sea cells relax towards their neighbours; hard zeros drew boxy contours.
sea = np.isnan(patch)
patch = np.where(sea, np.nanmin(patch), patch)
for _ in range(600):
    pad = np.pad(patch, 1, mode='edge')
    mean = (pad[:-2,1:-1]+pad[2:,1:-1]+pad[1:-1,:-2]+pad[1:-1,2:])/4
    patch = np.where(sea, mean, patch)
size = (1400, 891)
height = Image.fromarray(patch.astype('float32')).resize(size, Image.Resampling.BICUBIC)
h = np.asarray(height, dtype=float)
for axis in (0, 1, 0, 1):  # round off the resampling grid
    k = np.hanning(27); k /= k.sum()
    h = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 13, mode='edge'), k, 'valid'), axis, h)
gy, gx = np.gradient(h)
slope = np.hypot(gx, gy)+1e-6
def lines(step, width):
    offset = np.abs((h/step+.5) % 1-.5)*step/slope  # pixels to the nearest contour
    return np.clip(width-offset, 0, 1)*np.clip(step/slope/7, 0, 1)
alpha = np.maximum(lines(95, 1.05)*70, lines(475, 1.55)*105)
ink = np.zeros((*h.shape, 4), 'uint8')
ink[..., :3] = (58, 100, 87)
ink[..., 3] = alpha
ink[..., 3] = np.round(alpha/15)*15  # few levels keep the lossless file small
Image.fromarray(ink).save(art/'contours.webp', lossless=True, method=4)
