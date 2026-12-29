// Los dos formatos con representación directa de image, sobre un respaldo mínimo.
package main

func crops() {
	var out []byte
	for _, b := range []int{1, 4} {
		for _, w := range []int{1, 2, 5, 17, 31} {
			for _, h := range []int{1, 2, 4, 9} {
				for _, pad := range []int{0, 1, 3, 17} {
					step := w*b + pad
					s := shape{b, 3, step, 3 + (h-1)*step + w*b}
					raw := make([]byte, s.size)
					for i := range raw {
						raw[i] = 165
					}
					x, y := 0, 0
					if w > 2 {
						x = 1
					}
					if h > 2 {
						y = 1
					}
					for j := 0; j < h; j++ {
						for i := 0; i < w; i++ {
							for k := 0; k < b; k++ {
								val := byte(11 + 17*i + 37*j + 61*k)
								if i == x && j == y && k == 3 {
									val = 0
								}
								raw[3+j*step+i*b+k] = val
							}
						}
					}
					v := wrap(raw, s, w, h).sub(x, y, max(1, w-2), max(1, h-2))
					for j := 0; j < v.h; j++ {
						for i := 0; i < v.w; i++ {
							c := v.get(i, j)
							out = append(out, c[:b]...)
						}
					}
				}
			}
		}
	}
	if len(out) != 10780 {
		panic("corpus")
	}
	dump("crops.go.bin", out)
}
