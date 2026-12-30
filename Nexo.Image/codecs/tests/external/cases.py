"""Vectores pequeños del §8 con los bytes exactos del campo decisivo."""
from struct import pack,unpack_from

from vectors import bmp,BGRA,TABLE
from qoi_vectors import qoi


def table():
    h=bytes.fromhex
    for name,w,y,body,b in [
        ('hint',1,1,'ff11335500',3),
        ('cache-run',3,1,'c07f35',4),
        ('cache-diff',3,1,'6a7f35',4),
        ('diff',2,1,'407f',4),
        ('luma',2,1,'8000bfff',4),
        ('retain',2,1,'ff12345600fe010203',4),
        ('run',2,2,'c3',4),
        ('over',2,2,'c4',4),
        ('double-index',2,1,'0000',4),
        ('replace',3,1,'fe1900000100',4),
        ('absent',1,1,'',4),
    ]:
        yield name,w,y,qoi(w,y,h(body),b)
    yield 'marker',1,1,qoi(1,1,b'\xc0')[:-1]+b'\0'
    pixels = h('55331100efcdab80')
    yield 'unused',2,1,bmp(2,1,32,pixels)
    for dib in (56,108,124):
        for alpha in (0,128):
            yield f'a-{dib}-{alpha}',2,1,bmp(2,1,32,pixels[:-1]+bytes([alpha]),dib=dib,code=3,masks=BGRA)
    table = [(0,0,0),(51,34,17),(239,205,171)]
    for value in (47,63):
        yield 'index-'+str(value),3,1,bmp(3,1,4,bytes((1,value,204,204)),colors=table)
    yield 'expand',2,1,bmp(2,1,16,h('20084110'))
    masks = (0x3ff00000,0xffc00,0x3ff,0xc0000000)
    yield 'wide',1,1,bmp(1,1,32,pack('<I',0xc00c0003),dib=124,code=3,masks=masks)
    for bits,commands in [(8,'0201000201010202000005010001'),(4,'0212000201010221000005110001')]:
        yield 'delta-'+str(bits),5,3,bmp(5,3,bits,h(commands),code=1 if bits==8 else 2,colors=TABLE)
    for pad in (0,146):
        yield 'pad-'+str(pad),3,1,bmp(3,1,8,bytes((0,3,1,2,1,pad,0,1)),code=1,colors=TABLE)
    yield 'odd',5,1,bmp(5,1,4,h('000512121f920001'),code=2,colors=TABLE)
    yield 'contradiction',2,1,bmp(2,1,32,pixels,dib=124,masks=BGRA)
    masks = (0x3fc000,0x3f80,0x7f,0xffc00000)
    yield 'alpha-round',1,1,bmp(1,1,32,pack('<I',0xff800000),dib=124,code=3,masks=masks)


def floor16(w,h,kind,top,wire):
    green = 63 if kind=='rgb565' else 31
    start, = unpack_from('<I',wire,10)
    stride = (w*2+3)//4*4
    out = bytearray()
    for row in range(h):
        base = start+(row if top else h-1-row)*stride
        for x in range(w):
            word, = unpack_from('<H',wire,base+2*x)
            r,g,b = word//(32*(green+1))%32,word//32%(green+1),word%32
            out.extend([r*255//31,g*255//green,b*255//31,255])
    return bytes(out)
