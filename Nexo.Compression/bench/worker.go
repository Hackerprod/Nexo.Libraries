// Trabajador Go. Los límites de fragmento se aplican en los adaptadores
// de Reader y Writer. Los códecs conservan su propio almacenamiento.
package main

import (
	"bufio"
	"bytes"
	"compress/flate"
	"compress/gzip"
	"compress/zlib"
	"fmt"
	"io"
	"os"
	"runtime"
	"strconv"
	"time"
)

const seed = uint32(2166136261)

type config struct {
	mode                                    string
	encode                                  bool
	format, level, chunk, repeats, expected int
	target                                  int64
}

type counts struct {
	read, made, opens int
	hash              uint32
}

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func require(b bool) {
	if !b {
		panic("recuento inesperado")
	}
}
func num(i int) int { n, err := strconv.Atoi(os.Args[i]); must(err); return n }
func digest(h uint32, data []byte) uint32 {
	for _, b := range data {
		h = (h ^ uint32(b)) * 16777619
	}
	return h
}

func (c config) encoder(w io.Writer) io.WriteCloser {
	var writer io.WriteCloser
	var err error
	switch c.format {
	case 0:
		writer, err = flate.NewWriter(w, c.level)
	case 1:
		writer, err = zlib.NewWriterLevel(w, c.level)
	case 2:
		writer, err = gzip.NewWriterLevel(w, c.level)
	default:
		panic(c.format)
	}
	must(err)
	return writer
}

func (c config) decoder(r io.Reader) io.ReadCloser {
	var reader io.ReadCloser
	var err error
	switch c.format {
	case 0:
		reader = flate.NewReader(r)
	case 1:
		reader, err = zlib.NewReader(r)
	case 2:
		reader, err = gzip.NewReader(r)
	default:
		panic(c.format)
	}
	must(err)
	return reader
}

type fixed struct {
	buf []byte
	at  int
}

func (f *fixed) Write(p []byte) (int, error) {
	n := copy(f.buf[f.at:], p)
	f.at += n
	if n != len(p) {
		return n, io.ErrShortWrite
	}
	return n, nil
}

func (c config) whole(src, dst []byte) ([]byte, counts) {
	stats := counts{hash: seed}
	var data []byte
	if c.encode {
		var owned bytes.Buffer
		pre := fixed{buf: dst}
		var receiver io.Writer = &owned
		if c.mode == "pre" {
			receiver = &pre
		}
		w := c.encoder(receiver)
		n, err := w.Write(src)
		must(err)
		must(w.Close())
		stats.read = n
		if c.mode == "pre" {
			data = dst[:pre.at]
		} else {
			data = owned.Bytes()
		}
	} else {
		input := bytes.NewReader(src)
		r := c.decoder(input)
		if c.mode == "pre" {
			for {
				n, err := r.Read(dst[len(data):])
				data = dst[:len(data)+n]
				if err == io.EOF {
					break
				}
				must(err)
				require(n > 0 && len(data) < len(dst))
			}
		} else {
			var err error
			data, err = io.ReadAll(r)
			must(err)
		}
		must(r.Close())
		stats.read = len(src) - input.Len()
	}
	stats.made = len(data)
	return data, stats
}

type source struct {
	src               []byte
	file              *os.File
	size, chunk, used int
}

func (r *source) Read(p []byte) (int, error) {
	if len(p) > r.chunk {
		p = p[:r.chunk]
	}
	if r.file != nil {
		n, err := r.file.Read(p)
		r.used += n
		return n, err
	}
	if r.used == r.size {
		return 0, io.EOF
	}
	n := copy(p, r.src[r.used%len(r.src):])
	r.used += n
	return n, nil
}

type sink struct {
	file     *os.File
	chunk    int
	validate bool
	stats    *counts
}

func (w *sink) Write(data []byte) (int, error) {
	count := len(data)
	for len(data) > 0 {
		n := min(len(data), w.chunk)
		part := data[:n]
		if w.validate {
			w.stats.hash = digest(w.stats.hash, part)
		}
		if w.file != nil {
			made, err := w.file.Write(part)
			must(err)
			require(made == n)
		}
		w.stats.made += n
		data = data[n:]
	}
	return count, nil
}

func (c config) stream(src, dst, part []byte) counts {
	stats := counts{hash: seed}
	input := source{src: src, size: len(src) * c.repeats, chunk: c.chunk}
	receiver := sink{chunk: c.chunk, stats: &stats, validate: c.mode != "file"}
	if c.mode == "sink" {
		_, err := receiver.Write(src)
		must(err)
		stats.read = len(src)
		return stats
	}
	if c.mode == "file" {
		f, err := os.Open("input")
		must(err)
		input.file = f
		stats.opens++
	}
	if c.mode == "file" || c.target == 0 {
		f, err := os.Create("output")
		must(err)
		receiver.file = f
		stats.opens++
	}
	if c.encode {
		w := c.encoder(&receiver)
		if c.mode == "file" {
			for {
				n, err := input.Read(part)
				if n > 0 {
					made, e := w.Write(part[:n])
					must(e)
					require(made == n)
				}
				if err == io.EOF {
					break
				}
				must(err)
			}
		} else {
			for rep := 0; rep < c.repeats; rep++ {
				for i := 0; i < len(src); i += c.chunk {
					p := src[i:min(i+c.chunk, len(src))]
					n, err := w.Write(p)
					must(err)
					require(n == len(p))
					input.used += n
				}
			}
		}
		must(w.Close())
		stats.read = input.used
	} else {
		buffered := bufio.NewReaderSize(&input, c.chunk)
		r := c.decoder(buffered)
		for {
			n, err := r.Read(dst)
			if n > 0 {
				_, e := receiver.Write(dst[:n])
				must(e)
			}
			if err == io.EOF {
				break
			}
			must(err)
		}
		must(r.Close())
		stats.read = input.used - buffered.Buffered()
	}
	if input.file != nil {
		must(input.file.Close())
	}
	if receiver.file != nil {
		must(receiver.file.Close())
	}
	return stats
}

func main() {
	runtime.GOMAXPROCS(1)
	c := config{os.Args[1], num(2) == 1, num(3), num(4), num(5), num(6), num(7), int64(num(8))}
	var src, dst, part []byte
	if c.mode != "file" {
		var err error
		src, err = os.ReadFile("input")
		must(err)
	} else {
		part = bytes.Repeat([]byte{162}, c.chunk)
	}
	if c.mode == "pre" {
		dst = bytes.Repeat([]byte{161}, c.expected+1)
	}
	if c.mode == "flow" || c.mode == "file" {
		dst = bytes.Repeat([]byte{161}, c.chunk)
	}
	if c.target < 0 {
		fmt.Printf("0 0 %d %d 0 0 0 0 %d\n", len(src), len(dst), len(part))
		runtime.KeepAlive(src)
		runtime.KeepAlive(dst)
		runtime.KeepAlive(part)
		return
	}
	var calls int
	var elapsed int64
	var s counts
	var probe uint32
	for {
		if c.mode == "own" || c.mode == "pre" {
			start := time.Now()
			data, stats := c.whole(src, dst)
			elapsed += time.Since(start).Nanoseconds()
			s = stats
			if len(data) > 0 {
				probe += uint32(data[calls%len(data)])
			}
			if elapsed >= c.target {
				s.hash = digest(seed, data)
				if c.target == 0 {
					must(os.WriteFile("output", data, 0600))
				}
			}
		} else {
			start := time.Now()
			s = c.stream(src, dst, part)
			elapsed += time.Since(start).Nanoseconds()
		}
		require(c.target == 0 || s.made == c.expected)
		require(c.mode == "file" || s.read == len(src)*c.repeats)
		calls++
		if elapsed >= c.target {
			break
		}
	}
	fmt.Printf("%d %d %d %d %d %d 0 0 %d\n", elapsed, calls, s.read, s.made, s.hash, s.opens, probe)
}
