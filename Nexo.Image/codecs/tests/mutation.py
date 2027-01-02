"""Validación independiente de archivos completos con enteros Python y salida RGBA."""
from collections import Counter
from hashlib import sha256
import json
from random import Random
from struct import unpack_from

from vectors import Case, M, RGB555, err, rgba
from qoi_vectors import BLACK, EMPTY, MARK, hash4


class Reject(Exception):
    pass


def model(data):
    tag = 0
    pos = 0

    def fail(kind,field,pixel=-1,detail=0):
        raise Reject(err(kind,pos,field,pixel,detail,tag))

    def take(n,field,pixel=-1):
        nonlocal pos
        first = pos
        pos = min(len(data),pos+n)
        if pos-first < n:
            fail('Truncated',field,pixel)
        return data[first:pos]

    def limits(w,h,size):
        if w*h > M:
            fail('Image(Error.SizeOverflow)','Raster')
        if w > 32768:
            fail('Image(Error.WidthLimit)','Width')
        if h > 32768:
            fail('Image(Error.HeightLimit)','Height')
        if w*h > 2**20:
            fail('Image(Error.PixelLimit)','Raster')
        if size > 65536:
            fail('FileLimit','FileSize')

    signature = b'BM' if data[:1] == b'B' else b'qoif'
    for expected in signature:
        if take(1,'Signature')[0] != expected:
            fail('UnknownFormat','Signature')
    tag = 1 if signature == b'BM' else 2
    if tag == 2:
        w = int.from_bytes(take(4,'Width'),'big')
        h = int.from_bytes(take(4,'Height'),'big')
        channels = take(1,'Channels')[0]
        space = take(1,'ColorSpace')[0]
        for ok,field in [(w,'Width'),(h,'Height'),(channels in (3,4),'Channels'),(space<=1,'ColorSpace')]:
            if not ok:
                fail('InvalidHeader',field)
        limits(w,h,22+(w*h+61)//62)
        cache = [EMPTY]*64
        prev,last = BLACK,None
        output = bytearray()
        while len(output)<4*w*h:
            j = len(output)//4
            op = take(1,'Operation',j)[0]
            run = 1
            if op in (254,255):
                px = tuple(take(op-251,'Operation',j))+prev[op-251:]
            elif op < 64:
                if op == last:
                    fail('InvalidIndex','Operation',j)
                px = cache[op]
            elif op >= 192:
                run = op-191
                if run > w*h-j:
                    fail('InvalidRun','Operation',j)
                px = prev
            else:
                if op < 128:
                    delta = [(op>>k&3)-2 for k in (4,2,0)]
                else:
                    v = take(1,'Operation',j)[0]
                    dg = (op&63)-32
                    delta = [dg+(v>>4)-8,dg,dg+(v&15)-8]
                px = tuple((c+d)&255 for c,d in zip(prev,delta+[0]))
            cache[hash4(px)] = prev = px
            last = op
            output.extend(bytes(px)*run)
        for marker in MARK:
            if take(1,'Marker')[0] != marker:
                fail('InvalidMarker','Marker')
        if pos < len(data):
            fail('TrailingData','None')
        return bytes(output)

    size = int.from_bytes(take(4,'FileSize'),'little')
    reserved = take(4,'Reserved')
    off = int.from_bytes(take(4,'Offset'),'little')
    if size<18:
        fail('InvalidHeader','FileSize')
    if any(reserved):
        fail('InvalidHeader','Reserved')
    if not 18<=off<=size:
        fail('InvalidHeader','Offset')
    dib = int.from_bytes(take(4,'Dib'),'little')
    if dib<12 or off<14+dib:
        fail('InvalidHeader','Dib')
    if dib not in (12,40,52,56,108,124):
        fail('Unsupported','Dib',detail=dib)
    fixed = take(dib-4,'Dib')
    if dib == 12:
        w,height,planes,bits = unpack_from('<4H',fixed)
        code = declared = used = important = 0
    else:
        w,height,planes,bits,code,declared,used,important = unpack_from('<iiHHII8xII',fixed)
    if w<=0:
        fail('InvalidHeader','Width')
    if height in (0,-2**31):
        fail('InvalidHeader','Height')
    h = abs(height)
    if planes!=1:
        fail('InvalidHeader','Planes')
    if bits not in (1,4,8,24) and (dib==12 or bits not in (16,32)):
        fail('Unsupported','Depth',detail=bits)
    if code>3:
        fail('Unsupported','Compression',detail=code)
    if dib in (52,56) and code!=3:
        fail('Unsupported','Dib',detail=dib)
    if code and bits not in {1:(8,),2:(4,),3:(16,32)}[code]:
        fail('InvalidHeader','Compression')
    if height<0 and code in (1,2):
        fail('InvalidHeader','Height')
    if dib>=108:
        cs = unpack_from('<I',data,70)[0]
        if cs not in (0,0x73524742,0x57696e20):
            fail('Unsupported','ColorSpace',detail=cs)
        if dib==124:
            if any(data[126:134]):
                fail('InvalidHeader','Profile')
            if any(data[134:138]):
                fail('InvalidHeader','Reserved')
        alpha = unpack_from('<I',data,66)[0]
        if code==0 and alpha:
            fail('Unsupported','Mask',detail=alpha)
    stride = (w*bits+31)//32*4
    rle = code in (1,2)
    body = declared if rle else stride*h
    if body+off>M:
        fail('Image(Error.SizeOverflow)','FileSize')
    if rle and (body<2 or body%2):
        fail('InvalidHeader','ImageSize')
    if not rle and declared not in (0,body):
        fail('SizeMismatch','ImageSize')
    if off+body!=size:
        fail('SizeMismatch','FileSize')
    masks = RGB555 if bits==16 else ()

    def validate(ms):
        seen = 0
        for k,mask in enumerate(ms):
            if mask==0 and k==3:
                continue
            if not mask or mask>>bits or mask&seen or '0' in bin(mask)[2:].strip('0'):
                fail('InvalidMask','Mask')
            seen |= mask
        return ms

    extra = code==3 and dib==40
    if extra and off-pos<12:
        fail('InvalidMask','Mask')
    if code==3 and not extra:
        masks = validate(unpack_from('<3I' if dib==52 else '<4I',data,54))
    count = (used or 2**bits) if bits<=8 else used
    step = 3 if dib==12 else 4
    if (bits<=8 and count>2**bits) or (count and important>count) or pos+12*extra+step*count>off:
        fail('InvalidPalette','Palette')
    limits(w,h,size)
    if extra:
        masks = validate(unpack_from('<3I',take(12,'Mask')))
    table = []
    for _ in range(count):
        entry = take(step,'Palette')
        if step==4 and entry[3]:
            fail('InvalidPalette','Palette')
        table.append(entry[2::-1]+b'\xff')
    take(off-pos,'Offset')
    output = bytearray()

    def put(index):
        if index>=count:
            fail('InvalidIndex','Palette',len(output)//4)
        output.extend(table[index])

    if not rle:
        for _ in range(h):
            for x in range(w):
                if bits<=8:
                    if x*bits%8==0:
                        pair = take(1,'Raster',len(output)//4)[0]
                    put(pair >> (8-(x*bits%8)-bits) & ((1<<bits)-1))
                else:
                    word = take(bits//8,'Raster',len(output)//4)
                    if masks:
                        v = int.from_bytes(word,'little')
                        channels = tuple((510*(v&m)+m)//(2*m) if m else 255 for m in masks)
                        output.extend(rgba(channels))
                    else:
                        output.extend(word[2::-1]+b'\xff')
            take(stride-(w*bits+7)//8,'Padding')
    else:
        x = y = 0
        while True:
            if pos>=size:
                fail('SizeMismatch','ImageSize')
            a,b = take(2,'Operation')
            if a or b>=3:
                n = a or b
                if x+n>w or y>=h:
                    fail('InvalidRun','Operation',len(output)//4)
                literal = (bits*n+7)//8 if not a else 0
                if literal+literal%2 > size-pos:
                    fail('SizeMismatch','ImageSize')
                for i in range(n):
                    if not a and (bits==8 or i%2==0):
                        b = take(1,'Operation',len(output)//4)[0]
                    put(b if bits==8 else b&15 if i%2 else b>>4)
                if literal%2 and take(1,'Padding')[0] and bits==8:
                    fail('InvalidPadding','Padding')
                x += n
                continue
            if b==0:
                if y>=h:
                    fail('InvalidRun','Operation',len(output)//4)
                x,y = 0,y+1
            elif b==1:
                if pos!=size:
                    fail('SizeMismatch','ImageSize')
                x,y = 0,h
            else:
                if size-pos<2:
                    fail('SizeMismatch','ImageSize')
                dx,dy = take(2,'Operation')
                x,y = x+dx,y+dy
                if x>=w or y>=h:
                    fail('InvalidDelta','Operation',len(output)//4)
            output.extend(table[0]*(w*y+x-len(output)//4))
            if b==1:
                break
    if pos<len(data):
        fail('TrailingData','None')
    assert len(output)==w*h*4
    if height>0:
        return b''.join(output[p:p+4*w] for p in range(4*w*(h-1),-1,-4*w))
    return bytes(output)


def mutated(source,fmt,seed,seen):
    rng = Random(seed)
    partition = Random(seed+99380)
    pool = [c for c in source if c.error=='ok' and c.b==4 and not c.op and 20<=len(c.src)<=2048]
    offsets = (2,10,14,18,22,30,34,46,50) if fmt=='bmp' else (4,8)
    for i in range(2000):
        while True:
            original = rng.choice(pool)
            blob = bytearray(original.src)
            at = rng.randrange(len(blob))
            n = rng.randrange(1,min(len(blob)-at,25)+1)
            operation = ('bit','integer','delete','insert','repeat','truncate')[i%6]
            if operation=='bit':
                blob[at] ^= 1<<rng.randrange(8)
            elif operation=='integer':
                at = rng.choice(offsets)
                if at+4>len(blob):
                    continue
                value = rng.choice([0,1,32767,32768,32769,2**31-1,2**31,2**32-2,2**32-1])
                blob[at:at+4] = value.to_bytes(4,'little' if fmt=='bmp' else 'big')
            elif operation=='delete':
                del blob[at:at+n]
            elif operation=='insert':
                blob[at:at] = rng.randbytes(n)
            elif operation=='repeat':
                blob[at:at] = blob[at:at+n]
            else:
                del blob[at:]
            data = bytes(blob)
            if len(data)<=65536 and data not in seen and data!=original.src:
                seen.add(data)
                break
        try:
            output,error = model(data),'ok'
        except Reject as e:
            output,error = b'',str(e)
        yield Case(f'{fmt}-{seed}-{i}-{original.name}-{operation}',data,output,error=error,
                   mutation=True,seed=partition.randrange(1,2**31))


def groups(bmp,qoi):
    seen = set()
    for fmt,source in [('bmp',bmp),('qoi',qoi)]:
        for seed in (3031,3032):
            yield f'{fmt}-{seed}',list(mutated(source,fmt,seed,seen))
    assert len(seen)==8000
