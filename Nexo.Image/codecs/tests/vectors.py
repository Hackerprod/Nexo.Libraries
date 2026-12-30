"""Generador y oráculo escalar de BMP. Enteros Python y coordenadas lógicas."""
from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import permutations
import random
from struct import pack, pack_into, unpack_from

M = 2**63-1
BM = 1
QOI = 2
SRGB = 0x73524742
RGB555 = (0x7c00, 0x3e0, 31)
RGB565 = (0xf800, 0x7e0, 31)
BGRA = (0xff0000, 0xff00, 255, 0xff000000)
PALETTE = [(11,22,33), (55,99,0), (11,22,33)]
TABLE = [(48,32,16), (0,17,0), (64,128,255)]


@dataclass(frozen=True)
class Case:
    name: str
    src: bytes
    output: bytes = b''
    w: int = 1
    h: int = 1
    b: int = 4
    op: int = 0
    top: bool = False
    deep: bool = False
    error: str = 'ok'
    mutation: bool = False
    seed: int = 0

    def wire(self,i):
        flags = int(self.deep)+2*self.top+4*self.mutation
        return pack('>9I',i,self.op,self.b,self.w,self.h,flags,self.seed or i,len(self.src),len(self.output))+self.src+self.output


def err(kind,p,field='None',i=-1,detail=0,fmt=BM):
    return f'{kind} {fmt} {p} {i} {field} {detail}'


def set_field(data, offset, val, size=4):
    new = bytearray(data)
    new[offset:offset+size] = val.to_bytes(size,'little')
    return bytes(new)


def rgb_table(n):
    return [tuple((i*17+53*c+11)%256 for c in range(3)) for i in range(n)]


def indexed(row, bits, tail=False):
    # Concatenar en MSB, luego completar el byte parcial.
    n = (-len(row)*bits)%8
    acc = 0
    for index in row:
        acc = acc*(1<<bits)+index
    return ((acc<<n)+((1<<n)-1 if tail else 0)).to_bytes((len(row)*bits+n)//8,'big')


def bmp(w,h,bits,body,*,dib=40,code=0,top=False,colors=(),masks=(),gap=b'',cs=0,used=None,size=None,intent=0):
    dib_bytes = bytearray(dib)
    if dib == 12:
        pack_into('<IHHHH',dib_bytes,0,12,w,h,1,bits)
    else:
        pack_into('<IiiHHIIiiII',dib_bytes,0,dib,w,-h if top else h,1,bits,code,
                  len(body) if size is None else size,0,0,len(colors) if used is None else used,0)
    extra = b''.join(pack('<I',v) for v in masks)
    if dib >= 52:
        dib_bytes[40:40+len(extra)] = extra
        extra = b''
    if dib >= 108:
        pack_into('<I',dib_bytes,56,cs)
    if dib == 124:
        pack_into('<I',dib_bytes,108,intent)
    table = b''.join(bytes((b,g,r))+(b'' if dib == 12 else b'\0') for r,g,b in colors)
    head = dib_bytes+extra+table+gap
    off = 14+len(head)
    return pack('<2sIHHI',b'BM',off+len(body),0,0,off)+head+body


def logical(samples, w, h, top):
    rows = [b''.join(bytes(p) for p in samples[i:i+w]) for i in range(0,len(samples),w)]
    assert len(rows) == h
    return b''.join(rows if top else reversed(rows))


def rgba(c):
    if len(c) <= 2:
        return (c[0],)*3 + (c[1] if len(c) == 2 else 255,)
    return tuple(c)+(255,)*(4-len(c))


def raw(w,h,depth,*,dib=40,top=False,colors=(),masks=(),gap=b'',dirty=True,words=None,cs=0,used=None,size=None):
    body = bytearray()
    samples = []
    indices = []
    desc = masks or RGB555
    for j in range(h):
        if depth <= 8:
            row = [(x+j*3)%len(colors) for x in range(w)]
            body.extend(indexed(row,depth,dirty))
            samples.extend(rgba(colors[i]) for i in row)
            indices.append(bytes(row))
        else:
            for x in range(w):
                i = j*w+x
                n = (i*0x111119b1+0xabcd1234)%(1<<depth) if words is None else words[i]
                body.extend(n.to_bytes(depth//8,'little'))
                if masks or depth == 16:
                    pix = []
                    for mask in desc:
                        if mask:
                            pix.append((255*(n&mask)*2+mask)//(2*mask))
                        else:
                            pix.append(255)
                    samples.append(rgba(pix))
                else:
                    samples.append((n>>16&255,n>>8&255,n&255,255))
        body.extend((b'\xcc' if dirty else b'\0')*((-len(body))%4))
    data = bmp(w,h,depth,body,dib=dib,code=3 if masks else 0,colors=colors,masks=masks,
               gap=gap,top=top,cs=cs,used=used,size=size)
    out = logical(samples,w,h,top)
    idx = b''.join(indices if top else reversed(indices))
    return data,out,idx


def rgba_rows(rows,table):
    return b''.join(bytes(rgba(table[i])) for row in rows for i in row)


def positives():
    sizes = (1,2,3,4,5,7,8,9,31,32,33,257)
    for dib in (12,40,108,124):
        for bits in ([1,4,8,24] if dib == 12 else [1,4,8,16,24,32]):
            for k,w in enumerate(sizes):
                n = 2**bits if bits <= 8 else 0
                if dib != 12 and k%2 and n:
                    n = min(3,n)
                colors = rgb_table(n)
                if n > 2:
                    colors[2] = colors[0]
                if not n and dib != 12 and k%4 == 3:
                    colors = rgb_table(5)
                top = dib != 12 and k%2 == 1
                name = f'raw-{dib}-{bits}-{w}'
                data,out,indices = raw(w,2,bits,dib=dib,top=top,colors=colors,gap=bytes(range(k)),
                                       used=0 if bits<=8 and n == 2**bits else None,
                                       cs=(0,SRGB,0x57696e20)[k%3],size=0 if k%2 else None)
                yield Case(name,data,out,w,2,deep=k==1 or (dib==12 and bits!=8 and k==0))
                if bits <= 8:
                    assert rgba_rows([indices],colors) == out
                    yield Case(name+'-idx',data,indices,w,2,1,1)
    for dib in (40,52,56,108,124):
        for depth in (16,32):
            base = RGB565 if depth == 16 else BGRA[:3]
            for k,m in enumerate(permutations(base)):
                data,out,_ = raw(3,2,depth,dib=dib,top=k%2==1,masks=m,gap=b'\xff'*4,
                                 size=0 if k%2 else None)
                yield Case(f'mask-{dib}-{depth}-{k}',data,out,3,2,deep=k==0)
    for mask in [(0xf00,0xf0,15,0xf000),(0x7c00,0x3e0,31,0x8000),
                 (0x3ff00000,0xffc00,1023,0xc0000000),BGRA]:
        depth = 16 if max(mask) < 65536 else 32
        for dib in (56,108,124):
            data,out,_ = raw(3,1,depth,dib=dib,masks=mask,words=[0,(1<<depth)-1,1])
            yield Case(f'alpha-{depth}-{dib}-{mask[3]}',data,out,3,1)
    for name,masks,digest in [('555',(),'1f538bb325661be097b2540cb400b763b316e895ce695019dc1f0ce848950d51'),
                              ('565',RGB565,'eb917970f94794edac2c7560f3e35facee276a95975da5c344f9ca54f4de509e')]:
        data,out,_ = raw(256,256,16,top=True,masks=masks,words=range(65536))
        rgb = bytes(c for i,c in enumerate(out) if i%4 != 3)
        assert sha256(rgb).hexdigest() == digest
        yield Case('all-'+name,data,rgb,256,256,3)


def run_case(name,bits,body,rows,deep=True,dib=40):
    w,h = len(rows[0]),len(rows)
    data = bmp(w,h,bits,body,dib=dib,colors=TABLE,code=8//bits)
    yield Case(name,data,rgba_rows(rows,TABLE),w,h,deep=deep)
    yield Case(name+'-idx',data,b''.join(bytes(row) for row in rows),w,h,1,1,deep=deep)


def runs():
    for bits in (8,4):
        def op(n,k):
            return bytes((n,k*(1 if bits==8 else 17)))
        for dib in (40,108,124):
            content = '0201000201010202000005010001' if bits == 8 else '0212000201010221000005110001'
            rows = ['11111','00022','11000'] if bits == 8 else ['11111','00021','12000']
            yield from run_case(f'delta-{bits}-{dib}',bits,bytes.fromhex(content),
                                [list(map(int,line)) for line in rows],dib=dib)
        for n in (3,4,5,254,255):
            samples = [1+i%2 for i in range(n)]
            row = indexed(samples,bits,True)
            pad = (b'\x00' if bits == 8 else b'\x92')*(len(row)%2)
            body = bytes((0,n))+row+pad+b'\x00\x01'
            yield from run_case(f'literal-{bits}-{n}',bits,body,[samples],n<=5)
        for name,body,rows in [
            ('empty',b'\0\1',[[0]*5]*3),
            ('lines',b'\0\0'+op(2,1)+b'\0\0\0\0\0\1',[[0]*5,[1,1,0,0,0],[0]*5]),
            ('horizontal',b'\0\2\2\0'+op(3,2)+b'\0\1',[[0,0,2,2,2]]),
            ('vertical',b'\0\2\0\1'+op(2,2)+b'\0\1',[[2,2,0],[0,0,0]]),
            ('stay',b'\0\2\0\0'+op(1,2)+b'\0\1',[[2]])]:
            yield from run_case(f'{name}-{bits}',bits,body,rows)


def regressions():
    for dib in (40,56,108,124):
        for alpha in ([False] if dib == 40 else [True]):
            for a in (0,128):
                data,out,_ = raw(2,1,32,dib=dib,masks=BGRA if alpha else (),
                                 words=[0x113355,0xabcdef+a*(1<<24)])
                assert out == bytes((17,51,85,0 if alpha else 255,171,205,239,a if alpha else 255))
                yield Case(f'x-alpha-{dib}-{a}',data,out,2,deep=True)
    palette = [(0,0,0),(51,34,17),(239,205,171)]
    data = bmp(3,1,4,bytes.fromhex('012fcccc'),colors=palette)
    yield Case('odd',data,rgba_rows([[0,1,2]],palette),3,deep=True)
    yield Case('odd-idx',data,b'\0\1\2',3,1,1,1,deep=True)
    yield Case('odd-bad',set_field(data,67,63,1),w=3,deep=True,error=err('InvalidIndex',68,'Palette',2))
    yield Case('odd-type',data,w=3,b=3,op=1,error=err('InvalidArgument',66,'Raster'))
    data,out,_ = raw(2,1,16,words=[0x820,0x1041])
    assert out[4] == 33
    yield Case('555',data,out,2,deep=True)
    data,out,_ = raw(1,1,32,dib=124,masks=(0x3ff00000,0xffc00,1023,0xc0000000),words=[0xc00c0003])
    assert out == bytes([0,191,1,255])
    yield Case('10-bit',data,out,deep=True)
    masks = (0x3fc000,0x3f80,127,0xffc00000)
    data,out,_ = raw(1,1,32,dib=124,masks=masks,words=[0xff800000])
    assert out == bytes([0,0,0,255])
    yield Case('near-opaque',data,out,deep=True)
    yield Case('near-opaque-rgb',data,b=3,deep=True,error=err('Unrepresentable',142,'Raster',0))
    data,out,_ = raw(1,1,32,dib=124,masks=(0x3ff00000,0xffc00,1023,0xc0000000),words=[0xc0000001])
    yield Case('near-gray',data,b=1,deep=True,error=err('Unrepresentable',142,'Raster',0))
    data = bmp(3,1,8,bytes.fromhex('0003010201920001'),code=1,colors=TABLE)
    yield Case('bad-pad',data,w=3,deep=True,error=err('InvalidPadding',72,'Padding'))
    data = bmp(2,1,32,b'\0'*8,dib=124,masks=BGRA)
    yield Case('opaque-v5',data,w=2,deep=True,error=err('Unsupported',138,'Mask',detail=0xff000000))
    for cs,n,digest in [(0x4d424544,588,'2ce8b1c2dae7df85bcde1b64c15095615754f25644f3eb5044d2714f48a639cb'),
                        (0x4c494e4b,9,'0f876ac3d2395007f624a86b31ad71a3456b9123be253d4e5b91c690d842000a')]:
        data = bmp(1,1,24,bytes.fromhex('55331100'),dib=124,cs=cs,intent=4)
        data = set_field(set_field(set_field(data,126,128),130,n),2,142+n)
        assert sha256(data[:138]).hexdigest() == digest
        if n == 588:
            from PIL import ImageCms
            opaque = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            assert len(opaque) == n
            # El instante de creación del perfil no forma parte del archivo admitido.
            # Estabilizar únicamente esa fecha para el inventario de pruebas.
            opaque = opaque[:24]+pack('>6H',2026,12,29,0,0,0)+opaque[36:]
        else:
            opaque = bytes.fromhex('5a3a5c582e69636300')
        for trans,name in [(data[:138],'prefix'),(data+opaque,'whole')]:
            yield Case(f'profile-{cs}-{name}',trans,deep=True,error=err('Unsupported',138,'ColorSpace',detail=cs))
        yield Case(f'short-{cs}',data[:137],error=err('Truncated',137,'Dib'))
        data = set_field(data,70,SRGB)
        for zero in (0,126,130):
            bad = set_field(data,zero,0) if zero else data
            yield Case(f'invalid-profile-{cs}-{zero}',bad,error=err('InvalidHeader',138,'Profile'))
        clean = set_field(set_field(data,126,0),130,0)
        yield Case(f'size-{cs}',clean,error=err('SizeMismatch',138,'FileSize'))
        yield Case(f'valid-v5-{cs}',set_field(clean,2,142),bytes.fromhex('113355ff'))


def bmp_write(src,w,h,b,op,top):
    channels = [rgba(src[i:i+b]) for i in range(0,len(src),b)]
    ramp = op == 2 and b == 1
    if op == 2 and not ramp:
        op = 3 if b == 3 else 5
    colors = []
    masks = ()
    if ramp:
        bits, colors = 8, [(i,i,i) for i in range(256)]
    elif op >= 10:
        bits = (1,4,8)[op-10]
        colors = PALETTE[:min(3,1<<bits)]
    elif op >= 6:
        bits = 16
        if op in (8,9):
            masks = RGB565
    elif op == 3:
        bits = 24
    else:
        bits = 32
        if op == 5:
            masks = BGRA
    body = b''
    for y in (range(h) if top else reversed(range(h))):
        row = channels[y*w:(y+1)*w]
        if bits <= 8:
            encoded = indexed([r for r,*_ in row],bits)
        elif bits == 16:
            encoded = b''
            for c in row:
                x = 0
                for channel,m in zip(c,(31,63 if masks else 31,31)):
                    x = x*(m+1)+(channel*m*2+255)//510
                encoded += pack('<H',x)
        else:
            encoded = b''.join(bytes((blue,g,r,a if op == 5 else 0))[:bits//8] for r,g,blue,a in row)
        body += encoded.ljust((len(encoded)+3)//4*4,b'\0')
    return bmp(w,h,bits,body,dib=124 if op==5 else 40,code=3 if masks else 0,colors=colors,
               masks=masks,top=top,cs=SRGB if op==5 else 0,intent=4 if op==5 else 0)


def writers():
    for op in range(2,13):
        for top in [False,True]:
            for b in (range(1,5) if op < 10 else [1]):
                for w in [1,3,4,5,7,8,9,31,32,33]:
                    pixels = []
                    for i in range(2*w):
                        raw = [(11+17*i+53*j)%256 for j in range(b)]
                        if op >= 10:
                            raw = [i%(2 if op==10 else 3)]
                        elif op in (6,8):
                            raw = [((i+j)%2)*255 for j in range(b)]
                        if b%2 == 0 and op not in (2,5):
                            raw[-1] = 255
                        pixels.extend(raw)
                    src = bytes(pixels)
                    data = bmp_write(src,w,2,b,op,top)
                    yield Case(f'write-{op}-{top}-{b}-{w}',src,data,w,2,b,op,top,deep=w==3)
        if op not in (2,5):
            case = (bytes([23,26,27,0]),4) if op < 10 else (bytes([4]),1)
            kind,field = ('Unrepresentable','Raster') if op < 10 else ('InvalidIndex','Palette')
            yield Case(f'unwritable-{op}',case[0],b=case[1],op=op,error=err(kind,case[1],field,0),deep=True)
    for exact in (6,8):
        for i,m in enumerate((31,63 if exact == 8 else 31,31)):
            good = failures = max_diff = 0
            for v in range(256):
                src = bytearray(3)
                src[i] = v
                src = bytes(src)
                target = bmp_write(src,1,1,3,exact,False)
                y = (v*m+127)//255
                delta = abs(v-(y*255+m//2)//m)
                max_diff = max(max_diff,delta)
                name = f'channel-{exact}-{i}-{v}'
                yield Case(name+'-round',src,target,b=3,op=exact+1)
                if delta == 0:
                    yield Case(name,src,target,b=3,op=exact)
                    good += 1
                else:
                    yield Case(name,src,b=3,op=exact,error=err('Unrepresentable',3,'Raster',0))
                    failures += 1
            assert (good,failures,max_diff) == (m+1,255-m,4 if m==31 else 2)


def invalid():
    data = bmp(1,1,24,bytes(4))
    for off,n,size,kind,byte,field,detail in [
            (2,0,4,'InvalidHeader',14,'FileSize',0), (6,1,2,'InvalidHeader',14,'Reserved',0),
            (8,1,2,'InvalidHeader',14,'Reserved',0), (10,17,4,'InvalidHeader',14,'Offset',0),
            (10,59,4,'InvalidHeader',14,'Offset',0), (14,11,4,'InvalidHeader',18,'Dib',0),
            (14,41,4,'InvalidHeader',18,'Dib',0), (14,20,4,'Unsupported',18,'Dib',20),
            (18,0,4,'InvalidHeader',54,'Width',0), (18,0xffffffff,4,'InvalidHeader',54,'Width',0),
            (22,0,4,'InvalidHeader',54,'Height',0), (22,2**31,4,'InvalidHeader',54,'Height',0),
            (26,2,2,'InvalidHeader',54,'Planes',0), (30,3,4,'InvalidHeader',54,'Compression',0),
            (34,2,4,'SizeMismatch',54,'ImageSize',0), (2,59,4,'SizeMismatch',54,'FileSize',0),
            (46,0xffffffff,4,'InvalidPalette',54,'Palette',0)]:
        yield Case(f'bad-{off}-{n}',set_field(data,off,n,size),error=err(kind,byte,field,detail=detail))
    for off,n,size,field in [(28,i,2,'Depth') for i in (2,48,64)]+[(30,i,4,'Compression') for i in (4,5,6,11)]:
        yield Case(f'unsup-{off}-{n}',set_field(data,off,n,size),error=err('Unsupported',54,field,detail=n))
    for content,index in [(b'ZZ',1),(b'B0',2)]:
        yield Case(f'magic-{index}',content,error=err('UnknownFormat',index,'Signature',fmt=0))
    yield Case('empty',b'',error=err('Truncated',0,'Signature',fmt=0))
    yield Case('tail',data+b'\0',error=err('TrailingData',58),deep=True)
    yield Case('palette-intent',data,b=4,op=1,error=err('InvalidArgument',54,'Palette'))
    yield Case('os2',bmp(1,1,24,bytes(4),dib=64),error=err('Unsupported',18,'Dib',detail=64))
    for k,mask in enumerate([(0,7,8),(1,1,2),(3,12,0x50),(3,12,0x10000)]):
        yield Case(f'mask-bad-{k}',bmp(1,1,16,bytes(4),code=3,masks=mask),deep=True,error=err('InvalidMask',66,'Mask'))
    for k,data in enumerate([bmp(1,1,1,bytes(4),colors=TABLE),
                             bmp(1,1,4,bytes(4),colors=TABLE,used=4),
                             set_field(bmp(1,1,8,bytes(4),colors=TABLE),50,5)]):
        yield Case(f'table-bad-{k}',data,error=err('InvalidPalette',54,'Palette'))
    for bits in (4,24):
        data = bmp(1,1,bits,bytes(4),colors=TABLE)
        yield Case(f'table-reserved-{bits}',set_field(data,57,1,1),error=err('InvalidPalette',58,'Palette'))
        yield Case(f'table-cut-{bits}',data[:60],error=err('Truncated',60,'Palette'))
    for k,(body,kind,pixel,at) in enumerate([
            ('0200','InvalidRun',0,2),('000401020300','InvalidRun',0,2),
            ('00020100','InvalidDelta',0,4),('00020001','InvalidDelta',0,4),
            ('000000000001','InvalidRun',1,4), ('0100','SizeMismatch',-1,2),
            ('00010000','SizeMismatch',-1,2), ('0002','SizeMismatch',-1,2)]):
        data = bmp(1,1,8,bytes.fromhex(body),colors=TABLE,code=1)
        yield Case(f'rle-bad-{k}',data,deep=True,error=err(kind,66+at,'ImageSize' if kind=='SizeMismatch' else 'Operation',pixel))
    yield Case('rle-illegal-top',bmp(1,1,8,b'\0\1',top=True,code=1,colors=TABLE),error=err('InvalidHeader',54,'Height'))
    yield Case('rle-no-literal',bmp(4,1,8,b'\0\4',code=1,colors=TABLE),w=4,error=err('SizeMismatch',68,'ImageSize'))
    yield Case('rle-short',bmp(4,1,8,b'\0\4'+bytes(4)+b'\0\1',code=1,colors=TABLE)[:70],w=4,error=err('Truncated',70,'Operation',2))


def bitmap():
    yield from positives()
    yield from runs()
    yield from regressions()
    yield from writers()
    yield from invalid()
