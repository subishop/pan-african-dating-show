# the outline of the solid cream under the hero's lower pattern: a smooth line that follows the tops of its markings
from PIL import Image
import numpy as np
R = r'G:/My Drive/Agent/clients/oshay-duke-jackson/website-and-crm/'
op = np.array(Image.open(R+'img/hero-lock-bright.webp').convert('RGBA'))[:,:,3] > 128
W = op.shape[1]
top = np.where(op.any(0), op.argmax(0), op.shape[0]).astype(float)
env = np.min([np.roll(top, i) for i in range(-20, 21)], axis=0)
k = np.exp(-.5*(np.arange(-90, 91)/13.0)**2); k /= k.sum()
sm = sum(np.roll(env, i)*k[i+90] for i in range(-90, 91))
c = sm + 105; c = c.min() + (c - c.min())*.8
x_ = np.arange(W) * 2*np.pi / W; c = c + 8*np.sin(11*x_) + 5*np.sin(23*x_ + 1)
print("contour rows", c.min(), c.max())
Y0, Y1 = int(c.min())-4, int(c.max())+36
pts = [(x, c[x % W]) for x in range(0, W+1, 12)]
pts[-1] = (W, c[0]) if pts[-1][0] == W else pts[-1]
if pts[-1][0] != W: pts.append((W, c[0]))
d = "M0 %d" % round(pts[0][1]) + "".join("L%d %d" % (x, round(y)) for x, y in pts[1:]) + "V%dH0Z" % Y1
svg = "data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d' viewBox='0 %d %d %d'%%3E%%3Cpath d='%s'/%%3E%%3C/svg%%3E" % (W, Y1-Y0, Y0, W, Y1-Y0, d)
print("Y0", Y0, "Y1", Y1, "height/width", (Y1-Y0)/W, len(svg))
open('sc-contour.txt', 'w').write(svg)
