// Preparación y cotejo por filas. No se conserva otra superficie del tamaño de los datos.
package main

import (
	"fmt"
	"strconv"
)

type shape struct{ b, offset, stride, size int }

type job struct {
	op, w, h, b, d, a int
	extra             bool
	src, dst          shape
}

func number(s string) int {
	v, err := strconv.Atoi(s)
	if err != nil {
		panic(err)
	}
	return v
}

func parse(args []string) job {
	sizes := [6][2]int{{32, 32}, {257, 129}, {1920, 1080}, {3840, 2160}, {1, 4096}, {4096, 1}}
	wh := sizes[number(args[3])]
	j := job{op: number(args[1]), w: wh[0], h: wh[1], b: number(args[2]) + 1, d: number(args[4]), a: number(args[5]), extra: number(args[6]) == 1}
	j.src, j.dst = j.shape(false), j.shape(true)
	return j
}

func (j job) shape(dest bool) shape {
	if (dest && (j.op < 8 || j.op > 13)) || (!dest && (j.op == 12 || j.op == 13)) {
		return shape{}
	}
	b := j.b
	if dest && (j.op == 9 || j.op == 10) {
		b = 4
	}
	row := b * j.w
	if j.d == 0 || (dest && j.op != 9 && j.op != 11) {
		return shape{b, 0, row, row * j.h}
	}
	off, tail, pad := 5, 11, 3-row%2
	if dest {
		off, tail, pad = 7, 13, pad+4
	}
	return shape{b, off, row + pad, off + (j.h-1)*(row+pad) + row + tail}
}

func q(k int) [4]byte {
	v := byte(7 + 47*k)
	return [4]byte{v, v + 29, v + 58, v + 87}
}

func expand(p [4]byte, b int) [4]byte {
	switch b {
	case 1:
		return [4]byte{p[0], p[0], p[0], 255}
	case 2:
		return [4]byte{p[0], p[0], p[0], p[1]}
	case 3:
		return [4]byte{p[0], p[1], p[2], 255}
	default:
		return p
	}
}

func write(row []byte, x int, p [4]byte, b, orig int) {
	if b != orig {
		p = expand(p, orig)
	}
	copy(row[x*b:(x+1)*b], p[:b])
}

func (j job) expected(line, table []byte, y, b, inv int) {
	w, h := j.w, j.h
	switch j.op {
	case 3, 14:
		for k := ((y + 11*h - 11) * inv) % h; k < 1024; k += h {
			write(line, (37*k+7)%w, q(k), b, b)
		}
	case 4, 5:
		u, v := w, h
		if j.op == 5 {
			u, v = max(1, w/2), max(1, h/2)
		}
		if top := (h - v) / 2; y >= top && y < top+v {
			for i := 0; i < u; i++ {
				write(line, (w-u)/2+i, q(1), b, b)
			}
		}
	case 6:
		dx, dy := min(1, w-1), min(1, h-1)
		if y == 0 {
			write(line, 0, q(1), b, b)
		}
		if y >= dy {
			start := w - dx
			if y == h-1 && dy == 1 {
				start = dx
			}
			at := ((213*(y-dy))%256 + start - dx) * b
			copy(line[start*b:], table[at:at+(w-start)*b])
		}
	case 8, 9, 10, 11:
		if y == 0 {
			write(line, 0, q(1), b, j.b)
		}
	}
}

func (j job) surface(s shape, data []byte, dest, check, pages bool) {
	if len(data) != s.size {
		panic("longitud")
	}
	if s.size == 0 {
		return
	}
	n := j.w * s.b
	constant := dest && (!check || pages || j.op == 12 || j.op == 13)
	val := byte(57)
	if check && !pages && j.op == 12 {
		val = 0
	}
	if check && !pages && j.op == 13 {
		val = 2
	}
	var table [17408]byte
	var scratch [16384]byte
	line := scratch[:n]
	if !constant {
		for x := 0; x < j.w+255; x++ {
			p := [4]byte{17, 54, 91, 128}
			if j.a == 1 {
				c := byte(11 + 17*x)
				p = [4]byte{c, c + 61, c + 122, c + 183}
			}
			write(table[:], x, p, s.b, j.b)
		}
	}
	inv := 1
	if j.h > 1 && (j.op == 3 || j.op == 14) {
		for 53*inv%j.h != 1 {
			inv++
		}
	}
	margin := func(begin, end int) {
		for i := begin; i < end; i++ {
			if !check {
				data[i] = 165
			} else if data[i] != 165 {
				panic(fmt.Sprintf("margen %d", i))
			}
		}
	}
	margin(0, s.offset)
	for y := 0; y < j.h; y++ {
		at := s.offset + y*s.stride
		if constant {
			for i := range line {
				line[i] = val
			}
		} else {
			phase := (213 * y % 256) * s.b
			copy(line, table[phase:phase+n])
			if y == 0 && j.a == 1 && (j.b == 2 || j.b == 4) {
				line[s.b-1] = 0
			}
			if check && !pages {
				j.expected(line, table[:], y, s.b, inv)
			}
		}
		if !check {
			copy(data[at:at+n], line)
		} else {
			for i, v := range line {
				if data[at+i] != v {
					panic(fmt.Sprintf("fila %d byte %d observado %d esperado %d", y, i, data[at+i], v))
				}
			}
		}
		end := at + s.stride
		if y == j.h-1 {
			end = s.size
		}
		margin(at+n, end)
	}
}

func (j job) prepare(src, dst []byte, pages bool) ([]byte, []byte) {
	if len(src) != j.src.size {
		src = make([]byte, j.src.size)
	}
	j.surface(j.src, src, false, false, pages)
	if pages || j.op == 9 || j.op == 11 {
		if len(dst) != j.dst.size {
			dst = make([]byte, j.dst.size)
		}
		j.surface(j.dst, dst, true, false, pages)
	} else {
		dst = nil
	}
	return src, dst
}
