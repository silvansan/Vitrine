package web

import (
	"bytes"
	"fmt"
	"image"
	"image/color"
	_ "image/jpeg" // thumbnails are JPEG
	"image/png"
	"os"
	"strconv"
	"sync"
)

// Small PNG versions of the thumbnails for controllers such as Bitfocus Companion,
// which draw PNGs on their buttons and can't decode JPEG themselves:
// GET /m/thumb/{id}?w=72&h=41&dim=0 (w and h in pixels, dim 0–90 % darker).
// The picture is scaled to cover w×h and cropped in the middle.

const maxButtonSide = 512

type buttonImageKey struct {
	path      string
	mod       int64
	w, h, dim int
}

var buttonImages = struct {
	sync.Mutex
	m map[buttonImageKey][]byte
}{m: map[buttonImageKey][]byte{}}

// buttonImageSize reads w, h and dim from the query; ok is false when no size was asked for.
func buttonImageSize(q map[string][]string) (w, h, dim int, ok bool, err error) {
	get := func(name string) (int, error) {
		v := ""
		if vs := q[name]; len(vs) > 0 {
			v = vs[0]
		}
		if v == "" {
			return 0, nil
		}
		return strconv.Atoi(v)
	}
	if w, err = get("w"); err != nil {
		return
	}
	if h, err = get("h"); err != nil {
		return
	}
	if dim, err = get("dim"); err != nil {
		return
	}
	if w == 0 && h == 0 {
		return 0, 0, 0, false, nil
	}
	if w < 1 || h < 1 || w > maxButtonSide || h > maxButtonSide || dim < 0 || dim > 90 {
		return 0, 0, 0, false, fmt.Errorf("w and h must be 1–%d, dim 0–90", maxButtonSide)
	}
	return w, h, dim, true, nil
}

// buttonImage returns the PNG for the thumbnail at path, made once per size and file version.
func buttonImage(path string, w, h, dim int) ([]byte, error) {
	info, err := os.Stat(path)
	if err != nil {
		return nil, err
	}
	key := buttonImageKey{path: path, mod: info.ModTime().UnixNano(), w: w, h: h, dim: dim}
	buttonImages.Lock()
	b, found := buttonImages.m[key]
	buttonImages.Unlock()
	if found {
		return b, nil
	}
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	src, _, err := image.Decode(f)
	f.Close()
	if err != nil {
		return nil, err
	}
	var buf bytes.Buffer
	if err := png.Encode(&buf, coverScale(src, w, h, dim)); err != nil {
		return nil, err
	}
	b = buf.Bytes()
	buttonImages.Lock()
	if len(buttonImages.m) > 2000 { // a few MB at most; start again rather than track ages
		buttonImages.m = map[buttonImageKey][]byte{}
	}
	buttonImages.m[key] = b
	buttonImages.Unlock()
	return b, nil
}

// coverScale scales src to cover w×h (cropping the middle), averaging the source
// pixels under each target pixel, and darkens it by dim percent.
func coverScale(src image.Image, w, h, dim int) *image.RGBA {
	sb := src.Bounds()
	sw, sh := float64(sb.Dx()), float64(sb.Dy())
	// The source rectangle with the target's aspect ratio, centred.
	cw, ch := sw, sw*float64(h)/float64(w)
	if ch > sh {
		ch = sh
		cw = sh * float64(w) / float64(h)
	}
	x0 := float64(sb.Min.X) + (sw-cw)/2
	y0 := float64(sb.Min.Y) + (sh-ch)/2
	fx, fy := cw/float64(w), ch/float64(h)
	keep := uint32(100 - dim)

	dst := image.NewRGBA(image.Rect(0, 0, w, h))
	for ty := 0; ty < h; ty++ {
		ya := int(y0 + float64(ty)*fy)
		yb := max(int(y0+float64(ty+1)*fy), ya+1)
		yb = min(yb, sb.Max.Y)
		for tx := 0; tx < w; tx++ {
			xa := int(x0 + float64(tx)*fx)
			xb := max(int(x0+float64(tx+1)*fx), xa+1)
			xb = min(xb, sb.Max.X)
			var r, g, b, n uint32
			for y := ya; y < yb; y++ {
				for x := xa; x < xb; x++ {
					pr, pg, pb, _ := src.At(x, y).RGBA()
					r, g, b = r+pr, g+pg, b+pb
					n++
				}
			}
			if n == 0 {
				n = 1
			}
			dst.SetRGBA(tx, ty, color.RGBA{
				R: uint8(r / n * keep / 100 >> 8),
				G: uint8(g / n * keep / 100 >> 8),
				B: uint8(b / n * keep / 100 >> 8),
				A: 255,
			})
		}
	}
	return dst
}
