# builds the ragged cream edge: whole markings from the top of the lower hero piece, solid underneath
from PIL import Image, ImageFilter
import numpy as np, json, sys
R = r'G:/My Drive/Agent/clients/oshay-duke-jackson/website-and-crm/'
a = np.array(Image.open(R+'img/hero-lock-bright.webp').convert('RGBA'))[:,:,3]
print(json.load(open(R+'data/hero-strokes.json'))['w'])
W = a.shape[1]
op = a > 128
top = np.where(op.any(0), op.argmax(0), a.shape[0]).astype(float)
# envelope: highest marking within reach, then smoothed (wrapping, the drawing repeats sideways)
def roll(v, r, f): return f(np.stack([np.roll(v, i) for i in range(-r, r+1)]), axis=0)
env = roll(roll(top, 45, np.min), 45, np.max)   # closes the narrow gaps between markings
env = roll(env, 30, np.mean)
c = env + 150
y0 = 2300; y1 = int(c.max()) + 8
print(top.min(), c.min(), c.max())
yy = np.arange(y0, y1)[:,None]
solid = np.clip(yy - c[None,:] + .5, 0, 1)*255
out = np.maximum(a[y0:y1].astype(float), solid).astype(np.uint8)
im = np.zeros(out.shape+(4,), np.uint8); im[...,:3] = 255; im[...,3] = out
Image.fromarray(im).save(R+'img/hero-lock-edge.webp', lossless=True, method=6)
print(y1-y0)
bg = np.zeros(out.shape+(3,)) + (94,58,102); t = out[...,None]/255
Image.fromarray((bg*(1-t)+np.array((244,234,219))*t).astype(np.uint8)).save('sc-edge-preview.png')
