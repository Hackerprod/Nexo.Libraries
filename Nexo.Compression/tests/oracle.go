// Oráculo por lotes con tope por registro y consumo de un miembro o del archivo.
package main

import (
	"bufio"
	"bytes"
	"compress/flate"
	"compress/gzip"
	"compress/zlib"
	"encoding/binary"
	"errors"
	"image"
	"image/png"
	"io"
	"os"
)

const capBytes = 4 << 20

func decode(op byte, src []byte) ([]byte, int, error) {
	reader := bytes.NewReader(src)
	if op == 12 {
		img, err := png.Decode(reader)
		if err != nil {
			return nil, 0, err
		}
		gray, ok := img.(*image.Gray)
		if !ok || gray.Bounds() != image.Rect(0, 0, 2, 2) {
			return nil, 0, errors.New("dimensiones")
		}
		return gray.Pix, len(src) - reader.Len(), nil
	}
	var output bytes.Buffer
	for {
		before := reader.Len()
		var r io.ReadCloser
		var err error
		switch op / 2 {
		case 0:
			r = flate.NewReader(reader)
		case 1:
			r, err = zlib.NewReader(reader)
		case 2:
			var g *gzip.Reader
			g, err = gzip.NewReader(reader)
			if err == nil {
				g.Multistream(false)
				r = g
			}
		default:
			panic("operación")
		}
		if err != nil {
			return nil, 0, err
		}
		_, err = io.Copy(&output, io.LimitReader(r, int64(capBytes+1-output.Len())))
		closeErr := r.Close()
		if err != nil {
			return nil, 0, err
		}
		if closeErr != nil {
			return nil, 0, closeErr
		}
		if output.Len() > capBytes || reader.Len() >= before {
			return nil, 0, errors.New("límite")
		}
		if op != 5 || reader.Len() == 0 {
			break
		}
	}
	if op%2 == 1 && reader.Len() != 0 {
		return nil, 0, errors.New("sobrante")
	}
	return output.Bytes(), len(src) - reader.Len(), nil
}

func encode(op byte, src []byte) ([]byte, int, error) {
	var output bytes.Buffer
	var w io.WriteCloser
	var err error
	level := flate.DefaultCompression
	if op%2 == 1 {
		level = flate.NoCompression
	}
	switch (op - 6) / 2 {
	case 0:
		w, err = flate.NewWriter(&output, level)
	case 1:
		w, err = zlib.NewWriterLevel(&output, level)
	case 2:
		w, err = gzip.NewWriterLevel(&output, level)
	default:
		panic("operación")
	}
	if err != nil {
		return nil, 0, err
	}
	n, err := w.Write(src)
	if err != nil {
		return nil, 0, err
	}
	if err = w.Close(); err != nil {
		return nil, 0, err
	}
	return output.Bytes(), n, nil
}

func must(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	r := bufio.NewReader(os.Stdin)
	w := bufio.NewWriter(os.Stdout)
	for {
		op, err := r.ReadByte()
		if err == io.EOF {
			break
		}
		must(err)
		var size uint32
		must(binary.Read(r, binary.LittleEndian, &size))
		if size > capBytes {
			panic("tamaño de registro")
		}
		input := make([]byte, size)
		_, err = io.ReadFull(r, input)
		must(err)
		var data []byte
		var used int
		if op < 6 || op == 12 {
			data, used, err = decode(op, input)
		} else {
			data, used, err = encode(op, input)
		}
		if err != nil {
			used = -1
			data = nil
		}
		must(binary.Write(w, binary.LittleEndian, int32(used)))
		must(binary.Write(w, binary.LittleEndian, uint32(len(data))))
		_, err = w.Write(data)
		must(err)
	}
	must(w.Flush())
}
