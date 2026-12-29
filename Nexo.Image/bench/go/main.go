package main

import (
	"fmt"
	"os"
	"time"
)

func dump(name string, data []byte) {
	if err := os.WriteFile(name, data, 0600); err != nil {
		panic(err)
	}
}

func (j job) one(mode string, cycles int, expected int64) int64 {
	pages := mode == "paginas"
	start := time.Now()
	src, dst := j.prepare(nil, nil, pages)
	elapsed := time.Since(start).Nanoseconds()
	var total int64
	if !pages {
		src, dst, _, total = j.run(src, dst, 1)
		if total != expected {
			panic("suma de calentamiento")
		}
		src, dst = j.prepare(src, dst, false)
		src, dst, elapsed, total = j.run(src, dst, cycles)
		if total != int64(cycles)*expected {
			panic(fmt.Sprintf("suma %d, esperada %d", total, int64(cycles)*expected))
		}
	}
	j.surface(j.src, src, false, true, pages)
	j.surface(j.dst, dst, true, true, pages)
	if mode == "correccion" {
		dump("src.bin", src)
		dump("dst.bin", dst)
	}
	fmt.Println(cycles, elapsed, total, len(src), cap(src), len(dst), cap(dst))
	return elapsed
}

func main() {
	args := os.Args[1:]
	mode := args[0]
	if mode == "recortes" {
		crops()
		return
	}
	j := parse(args)
	cycles, expected := number(args[7]), int64(number(args[8]))
	switch mode {
	case "vacio":
		start := time.Now()
		fmt.Println(0, time.Since(start).Nanoseconds(), 0, 0, 0, 0, 0)
	case "piloto":
		var total int64
		for n := 1; n <= 16384; n *= 4 {
			elapsed := j.one(mode, n, expected)
			total += elapsed
			if elapsed >= 3000000 || total >= 100000000 {
				break
			}
		}
	default:
		j.one(mode, cycles, expected)
	}
}
