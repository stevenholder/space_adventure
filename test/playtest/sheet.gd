extends SceneTree
# godot --headless --script sheet.gd -- <out.png> <cols> <in.png>...  : a contact sheet, 640x360 cells
func _init():
	var a = OS.get_cmdline_user_args()
	var out = a[0]; var cols = int(a[1]); var ins = a.slice(2)
	var w = 640; var h = 360
	var rows = int(ceil(ins.size() / float(cols)))
	var sheet = Image.create(cols * w, rows * h, false, Image.FORMAT_RGB8)
	for i in ins.size():
		var im = Image.load_from_file(ins[i])
		im.convert(Image.FORMAT_RGB8)
		im.resize(w, h, Image.INTERPOLATE_BILINEAR)
		sheet.blit_rect(im, Rect2i(0, 0, w, h), Vector2i((i % cols) * w, (i / cols) * h))
	sheet.save_png(out)
	print("sheet ", out, " ", ins.size())
	quit()
