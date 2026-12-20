package web

import (
	"bytes"
	"image"
	"image/color"
	"image/jpeg"
	"image/png"
	"net/url"
	"os"
	"path/filepath"
	"testing"
)

func TestButtonImageSize(t *testing.T) {
	cases := []struct {
		q          string
		w, h, dim  int
		sized, bad bool
	}{
		{q: "v=abc", sized: false},
		{q: "w=72&h=41", w: 72, h: 41, sized: true},
		{q: "w=72&h=58&dim=40", w: 72, h: 58, dim: 40, sized: true},
		{q: "w=0&h=41", bad: true},
		{q: "w=9999&h=41", bad: true},
		{q: "w=72&h=41&dim=95", bad: true},
		{q: "w=x&h=41", bad: true},
	}
	for _, c := range cases {
		q, _ := url.ParseQuery(c.q)
		w, h, dim, sized, err := buttonImageSize(q)
		if c.bad {
			if err == nil {
				t.Errorf("%s: want an error", c.q)
			}
			continue
		}
		if err != nil || sized != c.sized || w != c.w || h != c.h || dim != c.dim {
			t.Errorf("%s: got %d %d %d %v %v", c.q, w, h, dim, sized, err)
		}
	}
}

func TestButtonImageCoversAndDims(t *testing.T) {
	// 160×90: a red left half and a blue right half.
	src := image.NewRGBA(image.Rect(0, 0, 160, 90))
	for y := 0; y < 90; y++ {
		for x := 0; x < 160; x++ {
			c := color.RGBA{200, 0, 0, 255}
			if x >= 80 {
				c = color.RGBA{0, 0, 200, 255}
			}
			src.SetRGBA(x, y, c)
		}
	}
	path := filepath.Join(t.TempDir(), "thumb.jpg")
	var jb bytes.Buffer
	if err := jpeg.Encode(&jb, src, &jpeg.Options{Quality: 95}); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, jb.Bytes(), 0o644); err != nil {
		t.Fatal(err)
	}

	b, err := buttonImage(path, 72, 72, 50)
	if err != nil {
		t.Fatal(err)
	}
	img, err := png.Decode(bytes.NewReader(b))
	if err != nil {
		t.Fatal(err)
	}
	if img.Bounds().Dx() != 72 || img.Bounds().Dy() != 72 {
		t.Fatalf("size %v", img.Bounds())
	}
	// Square crop of the middle: still red on the left, blue on the right, at half brightness.
	r, _, bl, _ := img.At(5, 36).RGBA()
	if r>>8 < 85 || r>>8 > 115 || bl>>8 > 20 {
		t.Errorf("left pixel r=%d b=%d", r>>8, bl>>8)
	}
	r, _, bl, _ = img.At(66, 36).RGBA()
	if bl>>8 < 85 || bl>>8 > 115 || r>>8 > 20 {
		t.Errorf("right pixel r=%d b=%d", r>>8, bl>>8)
	}
	// Second call comes from the cache.
	again, _ := buttonImage(path, 72, 72, 50)
	if !bytes.Equal(b, again) {
		t.Error("cache returned something else")
	}
}
