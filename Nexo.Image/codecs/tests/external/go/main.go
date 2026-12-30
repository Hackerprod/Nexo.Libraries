// Adaptador de la intersección con golang.org/x/image/bmp.
package main

import (
	"bytes"
	"fmt"
	"golang.org/x/image/bmp"
	"image"
	"image/color"
	"os"
	"strconv"
)

func must(ok bool) {
	if !ok {
		panic("las dimensiones o los argumentos son incorrectos")
	}
}
func main() {
	a := os.Args
	must(len(a) == 8 && a[2] == "bmp")
	w, _ := strconv.Atoi(a[5])
	h, _ := strconv.Atoi(a[6])
	b, _ := strconv.Atoi(a[7])
	raw, err := os.ReadFile(a[3])
	must(err == nil)
	var out bytes.Buffer
	if a[1] == "read" {
		im, err := bmp.Decode(bytes.NewReader(raw))
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(42)
		}
		must(im.Bounds() == image.Rect(0, 0, w, h))
		for y := 0; y < h; y++ {
			for x := 0; x < w; x++ {
				c := color.NRGBAModel.Convert(im.At(x, y)).(color.NRGBA)
				out.Write([]byte{c.R, c.G, c.B, c.A}[:b])
			}
		}
	} else {
		must(a[1] == "write" && len(raw) == w*h*b)
		im := image.NewNRGBA(image.Rect(0, 0, w, h))
		at := 0
		for y := 0; y < h; y++ {
			for x := 0; x < w; x++ {
				alpha := byte(255)
				if b == 4 {
					alpha = raw[at+3]
				}
				im.SetNRGBA(x, y, color.NRGBA{R: raw[at], G: raw[at+1], B: raw[at+2], A: alpha})
				at += b
			}
		}
		must(bmp.Encode(&out, im) == nil)
	}
	must(os.WriteFile(a[4], out.Bytes(), 0600) == nil)
}
