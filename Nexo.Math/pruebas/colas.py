"""D5. Colas de QR en la frontera subnormal, tras uno o varios pivotes."""
from fractions import Fraction
from itertools import permutations
import math

import numpy as np

from fronteras import S, bits, dot, require, root

SEED = 907579
MIXED_SEED = 1193


def schur(a):
    """Segundo oráculo, por complementos de Schur racionales sin sacar raíces."""
    m, n = a.shape
    columns = [[Fraction(float(x)) for x in column] for column in a.T]
    gram = [[dot(left, right) for right in columns] for left in columns]
    threshold = max(gram[i][i] for i in range(n))*Fraction(m*m, 2**104)
    order = list(range(n))
    rank = 0
    for i in range(n):
        j = max(range(i, n), key=lambda k: gram[order[k]][order[k]])
        order[i], order[j] = order[j], order[i]
        pivot = order[i]
        norm2 = gram[pivot][pivot]
        if not norm2:
            break
        if rank == i and norm2 > threshold:
            rank += 1
        for col in order[i+1:]:
            coefficient = gram[col][pivot]/norm2
            for row in order[i+1:]:
                gram[row][col] -= gram[row][pivot]*coefficient
    return order, rank


def direction(v):
    """Normaliza por razones de cuadrados exactos incluso si la norma redondearía a s."""
    values = [Fraction(float(x)) for x in v]
    square = dot(values, values)
    require(square > 0, "dirección nula")
    unit = [math.copysign(root(x*x/square), x) for x in values]
    return dict(diagonal=str(bits(root(square))), unitario=[str(bits(x)) for x in unit])


def entry(Case, record, family, a, small, tails=None, b=None):
    if b is None:
        b = np.zeros(len(a))
    c = record(Case, family, a, b, small)
    order, rank = schur(a)
    require((order,rank) == (c.expected["orden"],c.expected["rango"]), "pivotes y rango por Schur")
    c.expected["revisión"] = "D5"
    # En las familias de soportes separados se conocen las direcciones
    # residuales antes de hacer cualquier operación sobre los datos de Nexo.
    if tails:
        c.expected["direcciones"] = {str(order.index(j)): direction(v)
                                      for j, v in tails.items() if np.any(v)}
    return c


def fixed(Case, record):
    for m, h in ((3,1.),(3,S),(32,S),(3,2*S),(5,3*S),(17,S*2**50),(9,0.)):
        a = np.array([[2.,1.]]+[[0.,h]]*(m-1))
        yield entry(Case,record,"cola axial",a,True,{1:np.r_[0.,a[1:,1]]})
    a = np.array([[2.,1.],[2.,1.],[0.,S],[0.,S]])
    yield entry(Case,record,"cola oblicua",a,True,{1:[0.,0.,S,S]})
    a = np.array([[2.,1.,1.],[0.,S,0.],[0.,S,S],[0.,0.,S]])
    yield entry(Case,record,"colas encadenadas",a,True)
    for head in (1., 0.5, 2.**-24, 2.**996):
        for h in (S, S*2**26, S*2**51):
            a = np.array([[2*head,head,.5*head,.25*head],
                          [0.,9*h,0.,0.],[0.,12*h,0.,0.],
                          [0.,0.,3*h,0.],[0.,0.,4*h,0.],[0.,0.,0.,h]])
            tails = {j:np.r_[0.,a[1:,j]] for j in range(1,4)}
            yield entry(Case,record,"escalas locales",a,True,tails,np.arange(6.))


def review(Case, record):
    """La malla de 1.902 entradas de la tercera revisión, en el orden original."""
    powers = (0,1,2,3,4,10,17,23,30,33,36,*range(37,53))
    for e in powers:
        for m in (3,4,5,6,8,11,17,32):
            for j in range(4):
                a = np.zeros((m,2))
                a[0] = [2.,1.]
                a[1:,1] = S*2.**e*(1+np.arange(m-1)%max(1,j))
                if j%2:
                    a *= .25
                tail = np.r_[0.,a[1:,1]]
                if j>=2:
                    a, tail = a[::-1,::-1].copy(), tail[::-1]
                yield entry(Case,record,"cola axial",a,m==4 and j==0,{int(j<2):tail})
    for n in (3,4,5,6,8,10):
        for e in (0,1,2,4,10,20,30,40,52):
            for j in range(5):
                a = np.zeros((n+1,n))
                a[0] = 1.
                a[0,0] = 2.
                for k in range(1,n):
                    a[k:k+2,k] = S*2.**e*np.array([1+j,1-j])
                yield entry(Case,record,"colas encadenadas",a,n==3 and j==2)
    for e in (0,1,3,7,22,35,42,52):
        for k in (1,2,4,8):
            h = S*2.**e
            a = np.array([[2.,1.],[2.,1.],[0.,h],[0.,k*h]])
            tail = np.array([0.,0.,h,k*h])
            for perm in permutations(range(4)):
                p = list(perm)
                yield entry(Case,record,"cola oblicua",a[p],perm==(3,0,2,1),{1:tail[p]})


def delayed(Case, record):
    """Pares disjuntos con direcciones (3,4) y residuos subnormales tardíos."""
    rng = np.random.Generator(np.random.PCG64(SEED))
    for prefix in (1,2,3,5,8,12,16):
        for suffix in (1,2,4):
            m, n = 2*(prefix+suffix), prefix+suffix
            for power in (0,1,27,48,52):
                # Los términos del prefijo de cada columna final son
                # combinaciones exactas de las direcciones de la izquierda.
                a = np.zeros((m,n))
                for i in range(prefix):
                    v = np.array([3.,4.])*(prefix-i+1)
                    a[2*i:2*i+2,i] = v
                    a[2*i:2*i+2,prefix:] = v[:,None]*rng.choice([-.125,.125],suffix)
                for i in range(prefix,n):
                    a[2*i:2*i+2,i] = S*2.**power*np.array([1.,(-1.)**i*(n-i)])
                rows, cols = rng.permutation(m), rng.permutation(n)
                tails = a[:,prefix:].copy()
                tails[:2*prefix] = 0.
                vectors = {j:tails[rows,i-prefix] for j,i in enumerate(cols) if i >= prefix}
                yield entry(Case,record,"cola tardía",a[rows][:,cols],prefix==2 and suffix==2,
                            vectors,rng.integers(-7,8,m).astype(float))


def mixed(Case,record):
    """Las columnas tras un pivote (3,4) comparten soportes, con signos y dependencias."""
    rng = np.random.Generator(np.random.PCG64(MIXED_SEED))
    for n in (2,3,4,6,8,10):
        for trial in range(96):
            h = S*2**int(rng.integers(0,53))
            m = n+int(rng.integers(2,10))
            scale = (1.,.25,2.**-45,2.**-822,2.**970,2.**1019)[trial%6]
            a = np.zeros((m,n))
            a[:2,0] = [3.*scale,4.*scale]
            a[:2,1:] = a[:2,:1]*rng.choice([-.5,.25,.125],size=n-1)
            a[2:,1:] = h*rng.integers(-13,14,(m-2,n-1))
            if n>2 and trial%3==0:
                a[:,-1] = a[:,1]
            a = a[rng.permutation(m)][:,rng.permutation(n)]
            yield entry(Case,record,"cola densa",a,n==3 and trial%8==0,
                        b=rng.integers(-2,3,m).astype(float))


def sample(Case, record):
    yield from review(Case,record)
    yield from delayed(Case,record)
    yield from mixed(Case,record)
