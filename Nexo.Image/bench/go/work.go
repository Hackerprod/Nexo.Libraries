// Gray y NRGBA usan la API de image. En LA y RGB el descriptor intercalado es un control.
package main

import (
	"image"
	"image/color"
	"image/draw"
	"time"
)

type view struct {
	gray          *image.Gray
	rgba          *image.NRGBA
	data          []byte
	w, h, b, step int
}

//go:noinline
func wrap(data []byte, s shape, w, h int) view {
	pix := data[s.offset:]
	v := view{data: pix, w: w, h: h, b: s.b, step: s.stride}
	switch s.b {
	case 1:
		v.gray = &image.Gray{Pix: pix, Stride: s.stride, Rect: image.Rect(0, 0, w, h)}
	case 4:
		v.rgba = &image.NRGBA{Pix: pix, Stride: s.stride, Rect: image.Rect(0, 0, w, h)}
	}
	return v
}

func allocate(w, h, b int) view {
	v := view{w: w, h: h, b: b, step: w * b}
	switch b {
	case 1:
		v.gray = image.NewGray(image.Rect(0, 0, w, h))
		v.data = v.gray.Pix
	case 4:
		v.rgba = image.NewNRGBA(image.Rect(0, 0, w, h))
		v.data = v.rgba.Pix
	default:
		v.data = make([]byte, w*h*b)
	}
	return v
}

func (v view) sub(x, y, w, h int) view {
	if x < 0 || y < 0 || w <= 0 || h <= 0 || x+w > v.w || y+h > v.h {
		panic("rectángulo")
	}
	r := image.Rect(x, y, x+w, y+h)
	switch v.b {
	case 1:
		v.gray = v.gray.SubImage(r.Add(v.gray.Rect.Min)).(*image.Gray)
		v.data = v.gray.Pix
	case 4:
		v.rgba = v.rgba.SubImage(r.Add(v.rgba.Rect.Min)).(*image.NRGBA)
		v.data = v.rgba.Pix
	default:
		start := y*v.step + x*v.b
		v.data = v.data[start : start+(h-1)*v.step+w*v.b]
	}
	v.w, v.h = w, h
	return v
}

func (v view) row(y int) []byte {
	at := y * v.step
	switch v.b {
	case 1:
		at = v.gray.PixOffset(v.gray.Rect.Min.X, v.gray.Rect.Min.Y+y)
	case 4:
		at = v.rgba.PixOffset(v.rgba.Rect.Min.X, v.rgba.Rect.Min.Y+y)
	}
	return v.data[at : at+v.w*v.b]
}

func (v view) set(x, y int, p [4]byte) {
	switch v.b {
	case 1:
		v.gray.SetGray(v.gray.Rect.Min.X+x, v.gray.Rect.Min.Y+y, color.Gray{Y: p[0]})
	case 4:
		v.rgba.SetNRGBA(v.rgba.Rect.Min.X+x, v.rgba.Rect.Min.Y+y, color.NRGBA{R: p[0], G: p[1], B: p[2], A: p[3]})
	default:
		copy(v.data[y*v.step+x*v.b:y*v.step+(x+1)*v.b], p[:v.b])
	}
}

func (v view) get(x, y int) [4]byte {
	switch v.b {
	case 1:
		return [4]byte{v.gray.GrayAt(v.gray.Rect.Min.X+x, v.gray.Rect.Min.Y+y).Y}
	case 4:
		c := v.rgba.NRGBAAt(v.rgba.Rect.Min.X+x, v.rgba.Rect.Min.Y+y)
		return [4]byte{c.R, c.G, c.B, c.A}
	}
	var out [4]byte
	copy(out[:v.b], v.data[y*v.step+x*v.b:y*v.step+(x+1)*v.b])
	return out
}

func sum(p [4]byte) int64 {
	return int64(p[0]) + int64(p[1]) + int64(p[2]) + int64(p[3])
}

func sumBytes(p []byte) int64 {
	var total int64
	for _, v := range p {
		total += int64(v)
	}
	return total
}

func (v view) copy(src view, x, y, w, h, tx, ty int) {
	r := image.Rect(tx, ty, tx+w, ty+h)
	pt := image.Pt(x, y)
	switch v.b {
	case 1:
		draw.Draw(v.gray, r, src.gray, pt, draw.Src)
	case 4:
		draw.Draw(v.rgba, r, src.rgba, pt, draw.Src)
	default:
		for n := 0; n < h; n++ {
			i := n
			if ty > y {
				i = h - 1 - n
			}
			from, to := (i+y)*src.step+x*v.b, (i+ty)*v.step+tx*v.b
			copy(v.data[to:to+w*v.b], src.data[from:from+w*v.b])
		}
	}
}

func (v view) fill(x, y, w, h int, p [4]byte) {
	for j := y; j < y+h; j++ {
		line := v.row(j)[x*v.b : (x+w)*v.b]
		for i := 0; i < len(line); i += v.b {
			copy(line[i:i+v.b], p[:v.b])
		}
	}
}

func (v view) expandInto(dst view) {
	for y := 0; y < v.h; y++ {
		src, out := v.row(y), dst.row(y)
		if v.b == 4 {
			copy(out, src)
			continue
		}
		for x := 0; x < v.w; x++ {
			var c [4]byte
			copy(c[:], src[x*v.b:(x+1)*v.b])
			rgba := expand(c, v.b)
			copy(out[x*4:x*4+4], rgba[:])
		}
	}
}

func (j job) run(src, dst []byte, cycles int) ([]byte, []byte, int64, int64) {
	w, h, b := j.w, j.h, j.b
	u, v := max(1, w/2), max(1, h/2)
	x0, y0 := (w-u)/2, (h-v)/2
	dx, dy := min(1, w-1), min(1, h-1)
	var a, z view
	if j.op < 12 && !j.extra {
		a = wrap(src, j.src, w, h)
	}
	if (j.op == 9 || j.op == 11) && !j.extra {
		z = wrap(dst, j.dst, w, h)
	}
	n := 2
	if j.op <= 3 || j.op == 14 {
		n = 1024
	}
	var total int64
	length, capacity := len(src), cap(src)
	start := time.Now()
	for count := 0; count < cycles; count++ {
		for i := 0; i < n; i++ {
			k := i
			if j.op <= 2 {
				k = (i + count) % 1024
			}
			x, y := (37*k+7)%w, (53*k+11)%h
			switch j.op {
			case 0:
				s := a.sub((37*k+7)%(w-u+1), (53*k+11)%(h-v+1), u, v)
				total += sum(s.get(0, 0))
			case 1:
				total += sumBytes(a.row(y)[x*b : (x+1)*b])
			case 2:
				total += sum(a.get(x, y))
			case 3:
				a.set(x, y, q(k))
				total += sum(a.get(x, y))
			case 4:
				a.fill(0, 0, w, h, q(k))
				total += sum(a.get(x, y))
			case 5:
				a.fill(x0, y0, u, v, q(k))
				total += sum(a.get(x0, y0))
			case 6:
				sx, sy := k*dx, k*dy
				a.set(sx, sy, q(k))
				a.copy(a, sx, sy, w-dx, h-dy, dx-sx, dy-sy)
				total += sum(a.get(dx-sx, dy-sy))
			case 7:
				for r := 0; r < h; r++ {
					line := a.row(r)
					for t := range line {
						line[t] ^= 1
					}
				}
				total += sum(a.get(x, y))
			case 8, 9, 10, 11:
				if j.extra {
					p := q(k)
					copy(src[j.src.offset:], p[:])
					if j.d == 0 {
						copy(dst, src)
					} else {
						for r := 0; r < h; r++ {
							from, to := j.src.offset+r*j.src.stride, j.dst.offset+r*j.dst.stride
							copy(dst[to:to+w*b], src[from:from+w*b])
						}
					}
					total += sumBytes(dst[j.dst.offset : j.dst.offset+b])
					continue
				}
				a.set(0, 0, q(k))
				source := a
				if j.op == 8 || j.op == 10 {
					z = view{}
					dst = nil
					z = allocate(w, h, j.dst.b)
				}
				if j.op == 8 || j.op == 11 {
					z.copy(source, 0, 0, w, h, 0, 0)
				} else {
					source.expandInto(z)
				}
				total += sum(z.get(0, 0))
				if j.op == 8 || j.op == 10 {
					dst = z.data
				}
			case 12, 13:
				z = view{}
				dst = nil
				z = allocate(w, h, b)
				if j.op == 12 {
					total += sum(z.get(0, 0))
				} else {
					for idx, old := range z.data {
						total += int64(old)
						z.data[idx] = byte(1 + k)
					}
				}
				total += sum(z.get(w-1, h-1))
				dst = z.data
			case 14:
				pos := (y*w + x) * b
				p := q(k)
				copy(src[pos:pos+b], p[:b])
				borrowed := wrap(src, j.src, w, h)
				src = borrowed.data
				if len(src) != length || cap(src) != capacity {
					panic("transferencia")
				}
				total += sumBytes(src[pos : pos+b])
			}
		}
	}
	return src, dst, time.Since(start).Nanoseconds(), total
}
