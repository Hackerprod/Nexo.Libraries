"""Generadores complementarios con las mismas semillas, operaciones y orden que D1–D5."""
from collections import Counter
from fractions import Fraction as F
import math
import random

import numpy as np
from scipy.linalg import hadamard
import fronteras as f
import qr
from verificar import Case
from comun import exige, palabra, numero

M, S, E = f.M, f.S, f.EPS
Q = math.ulp(M)


def limites():
    rng = random.Random(335729)
    det = []
    for n in (2,3,5,9,17,33,65,97):
        for modo in ("bajo","alto","diminuto","máximo"):
            for t in range(36):
                meta = {"bajo":F(S)/2, "alto":F(M)+F(Q)/2, "diminuto":F(S)*(2*(1+t)+1)/2,
                        "máximo":F(M)-F(Q)/2}[modo]
                k = (meta.numerator.bit_length() - meta.denominator.bit_length()) // n
                valores = [math.ldexp(1.+rng.uniform(-.0625,.0625), k) for _ in range(n-1)]
                resto = meta / math.prod(F(x) for x in valores)
                if resto > math.ldexp(1., k+10):
                    shift = resto.numerator.bit_length()-resto.denominator.bit_length()-k
                    for i in range(shift):
                        valores[i%(n-1)] *= 2.
                    resto = meta / math.prod(F(x) for x in valores)
                valores.append(numero(palabra(float(resto)) + t%3 - 1))
                d = [v*rng.choice([-1,1]) for v in valores]
                a = np.diag(d)[rng.sample(range(n),n)]
                det.append(Case(19,n,n,0,(a,), "extremos", f.det_reference(a)))
    yield "determinantes", det
    normas = []
    for n in (2,3,4):
        for t in range(1000):
            x = [math.ldexp(rng.uniform(-.35,.35),1023) for _ in range(n-1)]
            meta = [F(M)+F(Q)/2,F(M)-F(Q)/2,F(M)][t%3]
            resto = meta**2 - sum(F(z)**2 for z in x)
            y = math.sqrt(float(resto / F(2**2046))) * (2.**1023)
            x.append(numero(palabra(y)+t%7-3))
            rng.shuffle(x)
            normas.append(f.norm_case(Case,x))
    yield "normas", normas
    ajustes = []
    for m in (2,3,5,8,13,21):
        for t in range(175):
            x = [rng.randint(-50,50) for _ in range(m)]
            y = [rng.randint(-50,50) for _ in range(m)]
            if sum(i*j for i,j in zip(x,y)) == 0:
                y = x.copy()
            a = np.array(x, float)[:,None] * ((1+t%17)*S)
            b = np.array(y, float) * ((1+t%19)*S)
            ajustes.append(Case(18,m,1,0,(a,b),"extremos",f.qr_reference(a,b)))
    yield "ajustes", ajustes


def direcciones():
    rng = random.Random(179129)
    casos = []
    clases = Counter()
    for e in (-1010,-800,-400,-54,-2,0,1,500,1018):
        for forma in ((1,),(3,4),(3,4,12)):
            for k in (1,2,3,6,13,24):
                for j in range(23):
                    if j <= 2:
                        v = [2**50+j-1]*k
                    elif j <= 6:
                        v = [2**52+j-5] + [rng.choice([0,1,2**20,2**25]) for _ in range(k-1)]
                    else:
                        v = [rng.randrange(1,2**(3*j-7 if j<=14 else 51)) for _ in range(k)]
                    v = [z*rng.choice([1,-1]) for z in v]
                    magnitud = sum(z*z for z in v)
                    t = math.isqrt(magnitud)
                    d = t + int(4*magnitud > (2*t+1)**2)
                    q = math.ldexp(1.,e)
                    a = np.array([[2.*x*q,-x*q] for x in forma]+[[0.,z*S] for z in v])
                    m = len(a)
                    filas, columnas = rng.sample(range(m),m), rng.sample([0,1],2)
                    b = np.zeros(m)
                    a = a[filas][:,columnas]
                    rango = 1+int(F(magnitud)*F(S)**2 > sum(F(2.*x*q)**2 for x in forma)*F(m*m,2**104))
                    c = qr.record(Case,"cola permutada",a,b,False)
                    exige((c.expected["rango"], c.expected["orden"]) == (rango,columnas), "rango y permutación")
                    unit = np.array([0.]*len(forma) + v, dtype=np.longdouble)[filas] / np.sqrt(np.longdouble(magnitud))
                    c.expected["direcciones"] = {"1": dict(diagonal=str(d), unitario=[str(palabra(x)) for x in unit])}
                    clases["subnormal" if d < 2**52 else "normal"] += 1
                    clases["rango " + str(rango)] += 1
                    casos.append(c)
    exige(clases == {"subnormal":2939, "normal":787, "rango 2":381, "rango 1":3345}, clases)
    return casos, clases


def matrices():
    rng = random.Random(151549)

    def caso(a, b=None):
        m,n = a.shape
        a = (a[rng.sample(range(m),m)][:,rng.sample(range(n),n)] *
             np.array([rng.choice([-1.,1.]) for _ in range(n)]))
        return Case(21,m,n,0,(a,np.zeros(m) if b is None else b))

    for m in (3,4,5,6,7,9,11,15,23,32):
        for n in sorted({2,min(m,4),min(m,6)}):
            for d in (-2,-1,0,1,2):
                h = numero(palabra(float(m)*E)+d)
                for e in (-1022,-800,-480,0,450,920,1020):
                    a = np.eye(m,n)*2.
                    a[:2,:2] = [[3.,-4*h],[4.,3*h]]
                    yield caso(np.ldexp(a,e))
    for n in (3,4,5,7,8,10,12,16):
        m = 1 << (n-1).bit_length()
        h = hadamard(m,dtype=float)[:,:n]
        for e in (-1074,-992,-495,-123,0,525,1000):
            for d in (-1,0,1):
                a = h.copy()
                a[:,-1] *= numero(palabra(m*E)+d)
                yield caso(np.ldexp(a,e))
    for n in (3,4,5,6,7,8):
        for t in range(50):
            m = n+t%4
            a = np.array([[rng.randint(-50,50) for _ in range(n)] for _ in range(m)],float)
            if t%3 == 0:
                a[:,2] = a[:,1]-a[:,0]
            elif t%3 == 1:
                a[:,-1] = a[:,1]
            else:
                a[:,1] = 0.
            if t%5 == 0:
                a[0,-1] = math.nextafter(a[0,-1],math.inf)
            yield caso(np.ldexp(a,rng.choice([-1000,-500,0,500,1000])))
    for m in (3,5,7):
        for n in (2,3):
            for _ in range(16):
                yield caso(np.array([[rng.choice([0.,S,1.,2.**-1000,2.**-100,M/4])
                                      for _ in range(n)] for _ in range(m)]))
    for n in (2,3,4,8,15,24,40):
        for t in range(25):
            m = n+(t*7)%13
            a = np.array([[rng.randint(-32,32) for _ in range(n)] for _ in range(m)],float) + np.eye(m,n)*256
            b = np.array([rng.randint(-100,100) for _ in range(m)],float)
            exige(np.linalg.cond(a) < 1000, "condición")
            yield caso(a,b)


def proyecciones():
    rng = random.Random(192391)

    def caso(x,y):
        a,b = np.array(x,float), np.array(y,float)
        if len(a) > 2:
            indices = rng.sample(range(len(a)),len(a))
            a,b = a[indices],b[indices]
        return Case(21,len(a),1,0,(a[:,None],b))

    for e in (-1074,-1070,-1022,-996,-666,-516,-500,-451,-450,-53,-1,0,1,53,451,800,1000):
        for p in (0,1,19,31,39,50,51,52,53,54,55,61,100,300,451,550,700,900,1000,1052,1200,1500,1800,2000):
            if e+p > 1020:
                continue
            for sign in (-1,1):
                a = [sign*math.ldexp(3.,e),math.ldexp(5.,e+p)]
                b = [math.ldexp(7.,min(1020,e+2*p)),0.]
                yield caso(a,b)
                yield caso(a[::-1],b[::-1])
    for i in range(2200):
        m = rng.randrange(1,7)
        e,k = rng.randrange(-1074,1014), rng.randrange(-1074,1014)
        x = [math.ldexp(rng.randint(1,31),max(-1074,e-rng.randint(0,1600))) for _ in range(m)]
        y = [math.ldexp(rng.randint(-31,31),max(-1074,k-rng.randint(0,1600))) for _ in range(m)]
        a,b = x+x, y+[-v for v in y]
        if i%3:
            a.append(math.ldexp(1.,rng.randrange(-1074,1014)))
            b.append(math.ldexp(1.,rng.randrange(-1074,1014)))
        yield caso(a,b)
    for _ in range(900):
        m = rng.randint(2,17)
        a,b = [[math.ldexp(rng.randint(-31,31),rng.randint(-1074,1014)) for _ in range(m)]
               for _ in range(2)]
        yield caso(a,b)
    for i in range(1,14):
        for y in (1.,2.,3.,4.,5.,7.,8.,13.,23.,33.):
            for z in (-1.,1.):
                yield caso([S*i*z,S*y],[y,-i*z])
