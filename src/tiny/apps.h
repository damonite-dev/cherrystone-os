// The smaller apps: pictures, paint, calculator, sheet, chat, ssh, tasks and screenshots
#include <map>
#include <functional>
#include <cmath>
#include <netdb.h>
#include <sys/socket.h>

static string low_ext(const string &p) { string e = fl_filename_ext(p.c_str()); for (auto &c : e) c = tolower(c); return e; }
static bool is_pic(const string &p) { string e = low_ext(p); return e == ".jpg" || e == ".jpeg" || e == ".png" || e == ".gif"; }
static string ask_name(const char *what, const char *first, const char *ext) { // where to save something in My files. Empty if they changed their mind
	const char *n = fl_input("%s", first, what); if (!n || !*n || strchr(n, '/')) return "";
	string p = string(HOME) + "/" + n; if (low_ext(p) != ext) p += ext;
	if (!access(p.c_str(), F_OK) && !fl_choice("%s is already there. Replace it?", "Cancel", "Replace", 0, base(p).c_str())) return "";
	return p;
}
static bool save_png(const string &p, const uchar *rgb, int w, int h) { // written next to it first, so a full drive can't ruin an old picture
	string t = p + ".new"; FILE *f = fopen(t.c_str(), "wb"); if (!f) return false;
	png_structp g = png_create_write_struct(PNG_LIBPNG_VER_STRING, 0, 0, 0); png_infop i = g ? png_create_info_struct(g) : 0;
	if (!i || setjmp(png_jmpbuf(g))) { png_destroy_write_struct(&g, &i); fclose(f); unlink(t.c_str()); return false; }
	png_init_io(g, f); png_set_compression_level(g, 3); png_set_IHDR(g, i, w, h, 8, PNG_COLOR_TYPE_RGB, PNG_INTERLACE_NONE, PNG_COMPRESSION_TYPE_DEFAULT, PNG_FILTER_TYPE_DEFAULT); png_write_info(g, i);
	for (int y = 0; y < h; y++) png_write_row(g, (png_bytep)rgb + y * w * 3);
	png_write_end(g, 0); png_destroy_write_struct(&g, &i); bool ok = !ferror(f); if (fclose(f)) ok = false;
	if (ok && rename(t.c_str(), p.c_str())) ok = false; if (!ok) unlink(t.c_str()); sync(); return ok;
}

struct App : Fl_Double_Window { // a window with a row of buttons on top
	int bx = 0;
	App(int w, int h, const char *t) : Fl_Double_Window(w, std::min(h, screen_h() - 32), t) {}
	Flat *bar_button(int w, const char *l, std::function<void()> f) {
		Flat *b = new Flat(bx, 0, w, 36, l); bx += w; b->clear_visible_focus(); b->callback([](Fl_Widget *, void *p) { (*(std::function<void()> *)p)(); }, new std::function<void()>(f)); return b; }
	void bar_end() { Fl_Box *b = new Fl_Box(FL_FLAT_BOX, bx, 0, w() - bx, 36, ""); b->color(LIGHT); }
};

// ---------- pictures ----------
struct Pictures : App {
	vector<string> l; int at = 0; Fl_RGB_Image *im = 0; bool show = false;
	struct View : Fl_Widget { Pictures *p; View(int x, int y, int w, int h, Pictures *p) : Fl_Widget(x, y, w, h), p(p) {}
		void draw() { fl_rectf(x(), y(), w(), h(), RGB(0x16171a)); if (p->im) p->im->draw(x() + (w() - p->im->w()) / 2, y() + (h() - p->im->h()) / 2);
			else { fl_color(FL_WHITE); fl_font(FL_HELVETICA, 16); fl_draw(p->l.empty() ? "No pictures in here" : "Can't open this one", x(), y(), w(), h(), FL_ALIGN_CENTER); } }
		void resize(int X, int Y, int W, int H) { bool n = W != w() || H != h(); Fl_Widget::resize(X, Y, W, H); if (n) p->load(); } } *v = 0;
	Pictures(string f) : App(640, 460, "Pictures") {
		string d = f.empty() ? HOME : f.substr(0, f.rfind('/')); DIR *h = opendir(d.c_str());
		if (h) { while (dirent *e = readdir(h)) if (e->d_name[0] != '.' && is_pic(e->d_name)) l.push_back(d + "/" + e->d_name); closedir(h); }
		std::sort(l.begin(), l.end()); for (size_t i = 0; i < l.size(); i++) if (l[i] == f) at = i;
		bar_button(70, "Back", [this] { go(-1); }); bar_button(70, "Next", [this] { go(1); });
		bar_button(100, "Slideshow", [this] { show = !show; Fl::remove_timeout(slide, this); if (show) Fl::add_timeout(4, slide, this); });
		bar_button(140, "Use as wallpaper", [this] { if (im) cfg_set("picture", l[at]); });
		bar_button(110, "Edit in Paint", [this] { if (im) run({"tiny", "paint", l[at]}); }); bar_end();
		v = new View(0, 36, w(), this->h() - 36, this); resizable(v); end(); size_range(500, 200); load();
	}
	static void slide(void *p) { ((Pictures *)p)->go(1); Fl::repeat_timeout(4, slide, p); }
	void go(int n) { if (l.empty()) return; at = (at + n + l.size()) % l.size(); load(); }
	void load() { if (!v) return; delete im; im = l.empty() ? 0 : load_picture(l[at], v->w(), v->h(), true); copy_label(l.empty() ? "Pictures" : base(l[at]).c_str()); v->redraw(); }
	int handle(int e) { if (e == FL_KEYBOARD || e == FL_SHORTCUT) { int k = Fl::event_key(); if (k == FL_Right || k == ' ') { go(1); return 1; } if (k == FL_Left) { go(-1); return 1; } } return Fl_Double_Window::handle(e); }
};

// ---------- paint ----------
struct Paint : App {
	enum { PEN, LINE, BOX, OVAL, FILL }; struct Pic { int w, h; vector<uchar> d; };
	Pic p; vector<Pic> undo; int tool = PEN, size = 4, sx = 0, sy = 0, lx = 0, ly = 0; unsigned ink = 0x1a1a1a; bool dirty = false, down = false; string path; Pic before; Flat *tools[5], *sizes[3];
	struct Canvas : Fl_Widget { Paint *a; Canvas(int x, int y, int w, int h, Paint *a) : Fl_Widget(x, y, w, h), a(a) {}
		void draw() { fl_push_clip(x(), y(), w(), h()); fl_rectf(x(), y(), w(), h(), RGB(0xb4bbc1)); fl_draw_image(a->p.d.data(), x(), y(), a->p.w, a->p.h, 3); fl_pop_clip(); }
		int handle(int e) { int X = Fl::event_x() - x(), Y = Fl::event_y() - y(); if (e == FL_PUSH) { a->press(X, Y); return 1; } if (e == FL_DRAG) { a->move(X, Y); return 1; } if (e == FL_RELEASE) { a->down = false; return 1; }
			if (e == FL_ENTER || e == FL_LEAVE) { window()->cursor(e == FL_ENTER ? FL_CURSOR_CROSS : FL_CURSOR_DEFAULT); return 1; } return 0; } } *c;
	Paint(string f) : App(680, 470, "Paint") {
		bar_button(60, "New", [this] { if (sure()) { fresh(); path = ""; undo.clear(); dirty = false; name(); c->redraw(); } }); bar_button(60, "Save", [this] { save(); }); bar_button(60, "Undo", [this] { if (undo.size()) { p = undo.back(); undo.pop_back(); c->redraw(); } });
		static const char *t[] = {"Pen", "Line", "Box", "Oval", "Fill"}, *s[] = {"Thin", "Medium", "Thick"};
		for (int i = 0; i < 5; i++) tools[i] = bar_button(56, t[i], [this, i] { tool = i; marks(); }); for (int i = 0; i < 3; i++) sizes[i] = bar_button(66, s[i], [this, i] { size = i == 0 ? 1 : i == 1 ? 4 : 12; marks(); }); bar_end();
		static const unsigned col[] = {0x1a1a1a, 0x5f6368, 0xb4bbc1, 0xffffff, 0x7a4a24, 0xd81e3c, 0xe0701c, 0xf0b429, 0x2e9b4f, 0x0f8f8a, 0x2b6fd6, 0x12307a, 0x6b4bc9, 0xe88ab0};
		Fl_Box *b = new Fl_Box(FL_FLAT_BOX, 0, 36, 36, h() - 36, ""); b->color(LIGHT); int sh = (h() - 36) / 14;
		for (int i = 0; i < 14; i++) { Flat *k = new Flat(4, 38 + i * sh, 28, sh - 4, "", RGB(col[i])); unsigned v = col[i]; k->clear_visible_focus(); k->callback([](Fl_Widget *w, void *p) { ((Paint *)w->window())->ink = (unsigned)(size_t)p; }, (void *)(size_t)v); }
		c = new Canvas(36, 36, w() - 36, h() - 36, this); end(); fresh(); marks();
		if (f.size()) { Fl_RGB_Image *i = load_picture(f, c->w(), c->h(), true); if (i) { p = {i->w(), i->h(), vector<uchar>(i->array, i->array + i->w() * i->h() * 3)}; delete i; if (low_ext(f) == ".png") path = f; } else fl_alert("Couldn't open that picture."); }
		name(); callback([](Fl_Widget *w, void *) { if (Fl::event() == FL_SHORTCUT) return; if (((Paint *)w)->sure()) exit(0); });
	}
	void fresh() { p = {c->w(), c->h(), vector<uchar>(c->w() * c->h() * 3, 255)}; }
	void name() { copy_label(((path.empty() ? "Paint" : base(path)) + (dirty ? " (not saved)" : "")).c_str()); }
	void marks() { for (int i = 0; i < 5; i++) { tools[i]->color(i == tool ? ACCENT : LIGHT); tools[i]->labelcolor(i == tool ? FL_WHITE : INK); } for (int i = 0; i < 3; i++) { bool on = size == (i == 0 ? 1 : i == 1 ? 4 : 12); sizes[i]->color(on ? ACCENT : LIGHT); sizes[i]->labelcolor(on ? FL_WHITE : INK); } redraw(); }
	bool sure() { if (!dirty) return true; int c = fl_choice("Save this picture first?", "Cancel", "Save", "Don't save"); return c == 2 || (c == 1 && save()); }
	bool save() { string t = path; if (t.empty()) t = ask_name("Name for this picture:", "picture.png", ".png"); if (t.empty()) return false;
		if (!save_png(t, p.d.data(), p.w, p.h)) { fl_alert("Couldn't save it. The drive might be full or read only."); return false; } path = t; dirty = false; name(); return true; }
	void put(int x, int y) { if (x < 0 || y < 0 || x >= p.w || y >= p.h) return; uchar *q = &p.d[(y * p.w + x) * 3]; q[0] = ink >> 16; q[1] = ink >> 8; q[2] = ink; }
	void dab(int x, int y) { int r = size / 2; if (!r) { put(x, y); return; } for (int j = -r; j <= r; j++) for (int i = -r; i <= r; i++) if (i * i + j * j <= r * r + 1) put(x + i, y + j); }
	void line(int x, int y, int X, int Y) { int n = std::max(abs(X - x), abs(Y - y)); for (int i = 0; i <= n; i++) dab(n ? x + (X - x) * i / n : x, n ? y + (Y - y) * i / n : y); }
	void flood(int x, int y) {
		if (x < 0 || y < 0 || x >= p.w || y >= p.h) return; auto at = [&](int i) { return (unsigned)p.d[i * 3] << 16 | p.d[i * 3 + 1] << 8 | p.d[i * 3 + 2]; };
		unsigned old = at(y * p.w + x); if (old == ink) return; vector<int> q{y * p.w + x};
		while (!q.empty()) { // a row at a time, so it doesn't need much memory
			int i = q.back(); q.pop_back(); if (at(i) != old) continue; int Y = i / p.w, a = i % p.w, b = a; while (a > 0 && at(Y * p.w + a - 1) == old) a--; while (b < p.w - 1 && at(Y * p.w + b + 1) == old) b++;
			for (int X = a; X <= b; X++) put(X, Y);
			for (int n : {Y - 1, Y + 1}) if (n >= 0 && n < p.h) for (int X = a; X <= b; X++) if (at(n * p.w + X) == old && (X == a || at(n * p.w + X - 1) != old)) q.push_back(n * p.w + X);
		}
	}
	void press(int x, int y) { undo.push_back(p); if (undo.size() > 5) undo.erase(undo.begin()); before = p; sx = lx = x; sy = ly = y; down = true; if (!dirty) { dirty = true; name(); } if (tool == FILL) { flood(x, y); down = false; } else if (tool == PEN) dab(x, y); c->redraw(); }
	void move(int x, int y) {
		if (!down) return; if (tool == PEN) { line(lx, ly, x, y); int r = size / 2 + 2, ax = std::min(lx, x) - r, ay = std::min(ly, y) - r; c->damage(FL_DAMAGE_ALL, c->x() + ax, c->y() + ay, abs(x - lx) + 2 * r, abs(y - ly) + 2 * r); lx = x; ly = y; return; }
		p = before; if (tool == LINE) line(sx, sy, x, y); else if (tool == BOX) { line(sx, sy, x, sy); line(x, sy, x, y); line(x, y, sx, y); line(sx, y, sx, sy); }
		else { double a = (x - sx) / 2., b = (y - sy) / 2., X = sx + a, Y = sy + b; int px = (int)(X + a), py = (int)Y; for (int i = 1; i <= 72; i++) { int nx = (int)lround(X + a * cos(i * M_PI / 36)), ny = (int)lround(Y + b * sin(i * M_PI / 36)); line(px, py, nx, ny); px = nx; py = ny; } }
		c->redraw();
	}
};

// ---------- sums, for the calculator and the spreadsheet ----------
struct Sum { // + - * / ^ % ( ) and, in a sheet, cells like B3 and SUM(A1:A9)
	const char *s; bool bad = false; std::function<double(int, int)> cell; int deep = 0;
	void sp() { while (*s == ' ') s++; }
	bool ref(int &c, int &r) { const char *q = s; if (!isalpha((uchar)*q)) return false; c = toupper(*q++) - 'A'; if (!isdigit((uchar)*q)) return false; r = 0; while (isdigit((uchar)*q) && r < 10000) r = r * 10 + *q++ - '0'; r--; s = q; return true; }
	double expr() { if (++deep > 200) bad = true; double v = term(); for (sp(); !bad && (*s == '+' || *s == '-'); sp()) { char o = *s++; double w = term(); v = o == '+' ? v + w : v - w; } deep--; return v; }
	double term() { double v = power(); for (sp(); !bad && (*s == '*' || *s == '/' || *s == '%'); sp()) { char o = *s++; double w = power(); if (o != '*' && w == 0) { bad = true; return 0; } v = o == '*' ? v * w : o == '/' ? v / w : fmod(v, w); } return v; }
	double power() { sp(); if (*s == '-') { s++; if (++deep > 200) { bad = true; return 0; } double v = -power(); deep--; return v; } double v = atom(); sp(); if (*s == '^' && !bad) { s++; if (++deep > 200) { bad = true; return 0; } v = pow(v, power()); deep--; } return v; }
	double atom() {
		sp(); if (bad) return 0; if (*s == '(') { s++; double v = expr(); sp(); if (*s == ')') s++; else bad = true; return v; }
		if (isdigit((uchar)*s) || *s == '.') { double v = 0, f = 1; bool any = false; while (isdigit((uchar)*s)) { v = v * 10 + *s++ - '0'; any = true; } if (*s == '.') { s++; while (isdigit((uchar)*s)) { f /= 10; v += (*s++ - '0') * f; any = true; } } if (!any) bad = true; return v; }
		string n; const char *q = s; while (isalpha((uchar)*q)) n += tolower(*q++); while (*q == ' ') q++;
		if (*q == '(' && n.size()) {
			s = q + 1; if (n == "sqrt") { double v = expr(); sp(); if (*s++ != ')' || v < 0) { bad = true; return 0; } return sqrt(v); }
			if (cell && (n == "sum" || n == "avg" || n == "average" || n == "min" || n == "max")) {
				int a, b, c, d; sp(); if (!ref(a, b)) { bad = true; return 0; } sp(); if (*s++ != ':') { bad = true; return 0; } sp(); if (!ref(c, d)) { bad = true; return 0; } sp(); if (*s++ != ')') { bad = true; return 0; }
				double t = 0, lo = 1e300, hi = -1e300; int k = 0; for (int y = std::min(b, d); y <= std::max(b, d); y++) for (int x = std::min(a, c); x <= std::max(a, c); x++) { double v = cell(x, y); if (std::isnan(v)) continue; t += v; lo = std::min(lo, v); hi = std::max(hi, v); k++; }
				return n == "sum" ? t : !k ? 0 : n == "min" ? lo : n == "max" ? hi : t / k;
			}
		}
		int c, r; if (cell && ref(c, r)) { double v = cell(c, r); return std::isnan(v) ? 0 : v; }
		if (n == "pi") { s += 2; return M_PI; } bad = true; return 0;
	}
	bool work(const string &t, double &v) { s = t.c_str(); bad = false; deep = 0; v = expr(); sp(); return !bad && !*s && std::isfinite(v); }
};
static string number(double v) { char b[40]; snprintf(b, sizeof b, "%.10g", v == 0 ? 0 : v); return b; }

struct Calc : App {
	Fl_Input *in; Fl_Box *out;
	Calc() : App(280, 380, "Calculator") {
		color(LIGHT); in = new Fl_Input(12, 12, 256, 34); in->textsize(20); in->when(FL_WHEN_ENTER_KEY | FL_WHEN_NOT_CHANGED); in->callback([](Fl_Widget *w, void *) { ((Calc *)w->window())->equals(); });
		out = new Fl_Box(12, 48, 256, 46); out->align(FL_ALIGN_RIGHT | FL_ALIGN_INSIDE | FL_ALIGN_CLIP); out->labelfont(THIN); out->labelsize(32); out->box(FL_FLAT_BOX); out->color(LIGHT);
		static const char *k[] = {"C", "(", ")", "/", "7", "8", "9", "*", "4", "5", "6", "-", "1", "2", "3", "+", "0", ".", "Del", "="}; int bh = (h() - 108) / 5;
		for (int i = 0; i < 20; i++) { bool eq = i == 19, op = i < 4 || i % 4 == 3; Flat *b = new Flat(12 + i % 4 * 65, 100 + i / 4 * bh, 61, bh - 4, k[i], eq ? ACCENT : op ? RGB(0xdfe1e4) : FL_WHITE, eq ? FL_WHITE : INK); b->labelsize(18); b->clear_visible_focus(); b->callback([](Fl_Widget *w, void *) { ((Calc *)w->window())->press(w->label()); }); }
		end(); in->take_focus();
	}
	void press(string k) { if (k == "=") equals(); else if (k == "C") { in->value(""); out->copy_label(""); } else if (k == "Del") { if (in->position()) in->cut(-1); } else in->insert(k.c_str()); in->take_focus(); }
	void equals() { if (!in->size()) return; Sum s; double v; string r = s.work(in->value(), v) ? number(v) : "?"; out->copy_label(r.c_str()); if (r != "?") { in->value(r.c_str()); in->position(in->size()); } redraw(); }
};

// ---------- sheet: a small spreadsheet that saves as .csv ----------
struct Sheet : App {
	enum { COLS = 26, ROWS = 200, CW = 90, RH = 24, HEAD = 40 }; std::map<int, string> d; int cx = 0, cy = 0, ox = 0, oy = 0; Fl_Input *in; Fl_Box *where; string path; bool dirty = false; vector<int> busy;
	struct Grid : Fl_Widget { Sheet *s; Grid(int x, int y, int w, int h, Sheet *s) : Fl_Widget(x, y, w, h), s(s) {} void draw() { s->paint(this); }
		int handle(int e) { if (e == FL_PUSH) { int c = (Fl::event_x() - x() - HEAD) / CW + s->ox, r = (Fl::event_y() - y() - RH) / RH + s->oy; if (Fl::event_x() > x() + HEAD && Fl::event_y() > y() + RH && c < COLS && r < ROWS) { s->store(); s->go(c, r); } return 1; }
			if (e == FL_MOUSEWHEEL) { s->oy = std::max(0, std::min(ROWS - 5, s->oy + Fl::event_dy() * 3)); redraw(); return 1; } return 0; } } *g;
	struct Entry : Fl_Input { Entry(int x, int y, int w, int h) : Fl_Input(x, y, w, h) {} int handle(int e) { if (e == FL_KEYBOARD) { Sheet *s = (Sheet *)window(); int k = Fl::event_key(), dx = 0, dy = 0; if (k == FL_Enter || k == FL_Down) dy = 1; else if (k == FL_Up) dy = -1; else if (k == FL_Tab) dx = Fl::event_state(FL_SHIFT) ? -1 : 1; else if (k == FL_Page_Down) dy = 15; else if (k == FL_Page_Up) dy = -15;
		else if (k == FL_Right && position() == size()) dx = 1; else if (k == FL_Left && position() == 0 && mark() == 0) dx = -1; if (dx || dy) { s->store(); s->go(s->cx + dx, s->cy + dy); return 1; } } return Fl_Input::handle(e); } };
	Sheet(string f) : App(690, 460, "Sheet") {
		bar_button(60, "New", [this] { store(); if (sure()) { d.clear(); path = ""; dirty = false; go(0, 0); name(); } }); bar_button(60, "Save", [this] { save(); }); where = new Fl_Box(120, 0, 50, 36); where->box(FL_FLAT_BOX); where->color(LIGHT); where->labelfont(SEMI);
		in = new Entry(170, 3, w() - 176, 30); g = new Grid(0, 36, w(), h() - 36, this); resizable(g); end();
		if (f.size()) { path = f; if (!load(slurp(f.c_str()))) { fl_alert("This sheet is bigger than %d rows or 26 columns, so I can only show it.\nSaving makes a new file, so nothing gets lost.", (int)ROWS); path = ""; } }
		go(0, 0); name(); callback([](Fl_Widget *w, void *) { if (Fl::event() == FL_SHORTCUT) return; Sheet *s = (Sheet *)w; s->store(); if (s->sure()) exit(0); });
	}
	bool load(const string &t) { // csv: commas between, quotes around things that have commas in them
		string c; bool q = false, all = true; int x = 0, y = 0; auto put = [&]() { if (c.size()) { if (x < COLS && y < ROWS) d[y * COLS + x] = c; else all = false; } c.clear(); };
		for (size_t i = 0; i < t.size(); i++) { char k = t[i]; if (q) { if (k == '"' && i + 1 < t.size() && t[i + 1] == '"') { c += '"'; i++; } else if (k == '"') q = false; else c += k; } else if (k == '"') q = true; else if (k == ',') { put(); x++; } else if (k == '\n') { put(); x = 0; y++; } else if (k != '\r') c += k; }
		put(); return all;
	}
	string text() { string o; int my = -1; for (auto &p : d) my = std::max(my, p.first / COLS); for (int y = 0; y <= my; y++) { int mx = -1; for (int x = 0; x < COLS; x++) if (d.count(y * COLS + x)) mx = x; for (int x = 0; x <= mx; x++) { if (x) o += ','; auto i = d.find(y * COLS + x); if (i == d.end()) continue; if (i->second.find_first_of(",\"\n") == string::npos) o += i->second; else { o += '"'; for (char k : i->second) { if (k == '"') o += '"'; o += k; } o += '"'; } } o += "\n"; } return o; }
	void name() { copy_label(((path.empty() ? "Sheet" : base(path)) + (dirty ? " (not saved)" : "")).c_str()); }
	bool sure() { if (!dirty) return true; int c = fl_choice("Save this sheet first?", "Cancel", "Save", "Don't save"); return c == 2 || (c == 1 && save()); }
	bool save() { store(); string p = path; if (p.empty()) p = ask_name("Name for this sheet:", "sheet.csv", ".csv"); if (p.empty()) return false; string o = text(), t = p + ".new"; FILE *f = fopen(t.c_str(), "w"); bool ok = f && fwrite(o.data(), 1, o.size(), f) == o.size(); if (f && fclose(f)) ok = false;
		if (!ok || rename(t.c_str(), p.c_str())) { unlink(t.c_str()); fl_alert("Couldn't save it. The drive might be full or read only."); return false; } sync(); path = p; dirty = false; name(); return true; }
	void store() { int k = cy * COLS + cx; string v = in->value(), old = d.count(k) ? d[k] : ""; if (v == old) return; if (v.empty()) d.erase(k); else d[k] = v; dirty = true; name(); g->redraw(); }
	void go(int x, int y) {
		cx = std::max(0, std::min(COLS - 1, x)); cy = std::max(0, std::min(ROWS - 1, y)); int vc = (g->w() - HEAD) / CW, vr = g->h() / RH - 1; if (cx < ox) ox = cx; if (cx >= ox + vc) ox = cx - vc + 1; if (cy < oy) oy = cy; if (cy >= oy + vr) oy = cy - vr + 1;
		where->copy_label((string(1, 'A' + cx) + std::to_string(cy + 1)).c_str()); int k = cy * COLS + cx; in->value(d.count(k) ? d[k].c_str() : ""); in->position(in->size(), 0); in->take_focus(); redraw();
	}
	bool wrong = false; std::map<int, double> known; // what each cell came to, so long chains stay quick
	double value(int x, int y) { // nan when it isn't a number
		if (x < 0 || y < 0 || x >= COLS || y >= ROWS) return NAN; int k = y * COLS + x; auto i = d.find(k); if (i == d.end()) return NAN; if (known.count(k)) return known[k];
		if (std::find(busy.begin(), busy.end(), k) != busy.end() || busy.size() > 300) { wrong = true; return NAN; }
		string t = i->second; Sum s; double v; bool f = t[0] == '='; if (f) { t = t.substr(1); s.cell = [this](int a, int b) { return value(a, b); }; } else { char *e; v = strtod(t.c_str(), &e); while (*e == ' ') e++; return *e || e == t.c_str() || !std::isfinite(v) ? NAN : known[k] = v; }
		busy.push_back(k); bool ok = s.work(t, v); busy.pop_back(); if (!ok) wrong = true; return ok && !wrong ? known[k] = v : NAN;
	}
	string shown(int x, int y, bool &num) { auto i = d.find(y * COLS + x); num = false; if (i == d.end()) return ""; wrong = false; double v = value(x, y); if (std::isnan(v)) return i->second[0] == '=' ? "?" : i->second; num = true; return i->second[0] == '=' ? number(v) : i->second; }
	void paint(Grid *g) {
		known.clear(); int X = g->x(), Y = g->y(), W = g->w(), H = g->h(); fl_push_clip(X, Y, W, H); fl_rectf(X, Y, W, H, FL_WHITE); fl_rectf(X, Y, W, RH, LIGHT); fl_rectf(X, Y, HEAD, H, LIGHT);
		for (int c = ox; c < COLS && HEAD + (c - ox) * CW < W; c++) { int x = X + HEAD + (c - ox) * CW; fl_font(SEMI, 13); fl_color(c == cx ? ACCENT : DIM); char b[2] = {(char)('A' + c), 0}; fl_draw(b, x, Y, CW, RH, FL_ALIGN_CENTER);
			for (int r = oy; r < ROWS && (r - oy + 1) * RH < H; r++) { int y = Y + (r - oy + 1) * RH; fl_color(RGB(0xdfe1e4)); fl_rect(x, y, CW + 1, RH + 1); bool num; string t = shown(c, r, num); if (t.size()) { fl_push_clip(x + 1, y + 1, CW - 1, RH - 1); fl_color(INK); fl_font(FL_HELVETICA, 14); fl_draw(t.c_str(), x + 5, y, CW - 10, RH, num ? FL_ALIGN_RIGHT : FL_ALIGN_LEFT, 0, 0); fl_pop_clip(); } } }
		for (int r = oy; r < ROWS && (r - oy + 1) * RH < H; r++) { fl_font(SEMI, 13); fl_color(r == cy ? ACCENT : DIM); fl_draw(std::to_string(r + 1).c_str(), X, Y + (r - oy + 1) * RH, HEAD, RH, FL_ALIGN_CENTER); }
		if (cx >= ox && cy >= oy) { int x = X + HEAD + (cx - ox) * CW, y = Y + (cy - oy + 1) * RH; fl_color(ACCENT); fl_rect(x, y, CW + 1, RH + 1); fl_rect(x + 1, y + 1, CW - 1, RH - 1); } fl_pop_clip();
	}
};

// ---------- chat: IRC, without encryption ----------
struct Chat : App {
	Fl_Input *host, *nick, *room, *in; Flat *join; Fl_Text_Display *log; Fl_Text_Buffer buf; int fd = -1; string got, me, chan; bool in_room = false; pid_t kid = 0;
	Chat() : App(620, 440, "Chat") {
		Fl_Box *b = new Fl_Box(FL_FLAT_BOX, 0, 0, w(), 44, ""); b->color(LIGHT); auto f = [&](const char *l, int x, int bw, string v) { Fl_Input *i = new Fl_Input(x, 7, bw, 30, l); i->labelsize(14); i->textsize(15); i->value(v.c_str()); return i; }; auto or_ = [](string a, string b) { return a.empty() ? b : a; };
		host = f("Server", 62, 160, or_(cfg("chat.host"), "irc.libera.chat")); nick = f("Name", 272, 96, or_(cfg("chat.nick"), "tiny" + std::to_string(rand() % 9000 + 1000))); room = f("Room", 420, 96, cfg("chat.room")); join = new Flat(526, 7, 84, 30, "Join", ACCENT, FL_WHITE); join->callback([](Fl_Widget *w, void *) { ((Chat *)w->window())->start(); });
		log = new Fl_Text_Display(0, 44, w(), h() - 82); log->box(PAD); log->buffer(buf); log->textfont(FL_HELVETICA); log->textsize(15); log->wrap_mode(Fl_Text_Display::WRAP_AT_BOUNDS, 0); log->hide_cursor();
		in = new Fl_Input(4, h() - 34, w() - 8, 30); in->when(FL_WHEN_ENTER_KEY | FL_WHEN_NOT_CHANGED); in->callback([](Fl_Widget *w, void *) { ((Chat *)w->window())->typed(); }); resizable(log); end(); size_range(620, 240);
		add("Pick a room, like #retrocomputing, and press Join. This chat isn't encrypted, so don't type passwords or anything private here.");
	}
	~Chat() { stop(""); }
	static string clean(const string &s) { string o; for (size_t i = 0; i < s.size(); i++) { uchar c = s[i]; if (c == 3) { int n = 0; while (n < 2 && isdigit((uchar)s[i + 1])) { i++; n++; } if (n && s[i + 1] == ',' && isdigit((uchar)s[i + 2])) { i += 2; if (isdigit((uchar)s[i + 1])) i++; } } else if (c >= 32) o += c; } return o; } // without the color codes some people use
	void add(const string &s) { buf.append((clean(s) + "\n").c_str()); if (buf.length() > 60000) buf.remove(0, buf.line_start(20000)); log->insert_position(buf.length()); log->show_insert_position(); }
	void send(string s) { for (auto &c : s) if (c == '\r' || c == '\n') c = ' '; if (s.size() > 500) s.resize(500); s += "\r\n"; if (fd >= 0 && ::send(fd, s.data(), s.size(), MSG_NOSIGNAL) < 0) stop("The connection broke."); }
	void stop(const string &why) { if (fd >= 0) { Fl::remove_fd(fd); close(fd); } fd = -1; in_room = false; join->label("Join"); join->redraw(); if (why.size()) add(why); }
	void start() {
		if (fd >= 0) { send("QUIT :bye"); stop("You left."); return; }
		me = nick->value(); chan = room->value(); string h = host->value(); if (chan.size() && chan[0] != '#') chan = "#" + chan; auto ok = [](const string &s) { return s.size() && s.find_first_of(" ,:\r\n") == string::npos; }; if (!ok(me) || !ok(chan) || !ok(h)) { fl_message("Fill in a server, a name and a room, without spaces."); return; }
		cfg_set("chat.host", h); cfg_set("chat.nick", me); cfg_set("chat.room", chan); add("Connecting to " + h + "..."); Fl::check(); Fl::flush();
		struct addrinfo hint, *r = 0; memset(&hint, 0, sizeof hint); hint.ai_socktype = SOCK_STREAM; hint.ai_family = AF_INET; if (getaddrinfo(h.c_str(), "6667", &hint, &r) || !r) { add("Can't find that server. Is the internet connected?"); return; }
		fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0); struct timeval t = {15, 0}; setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &t, sizeof t); if (connect(fd, r->ai_addr, r->ai_addrlen)) { freeaddrinfo(r); stop("The server didn't answer."); return; } freeaddrinfo(r);
		join->label("Leave"); join->redraw(); got = ""; Fl::add_fd(fd, FL_READ, [](FL_SOCKET, void *v) { ((Chat *)v)->read_some(); }, this); send("NICK " + me); send("USER tiny 0 * :Cherrystone Tiny"); in->take_focus();
	}
	void read_some() { char b[2048]; int n = recv(fd, b, sizeof b, 0); if (n <= 0) { stop("The server closed the connection."); return; } got.append(b, n); if (got.size() > 65536) got.clear(); size_t i; while (fd >= 0 && (i = got.find('\n')) != string::npos) { string l = got.substr(0, i); got.erase(0, i + 1); if (l.size() && l.back() == '\r') l.pop_back(); line(l); } }
	void line(string l) {
		string from; if (l.size() && l[0] == ':') { size_t i = l.find(' '); if (i == string::npos) return; from = l.substr(1, i - 1); l = l.substr(i + 1); size_t e = from.find('!'); if (e != string::npos) from = from.substr(0, e); }
		string last; size_t c = l.find(" :"); if (c != string::npos) { last = l.substr(c + 2); l = l.substr(0, c); } auto a = split(l, ' '); if (a.empty()) return; string k = a[0]; if (last.empty() && a.size() > 1) last = a.back();
		if (k == "PING") send("PONG :" + last); else if (k == "001") send("JOIN " + chan); else if (k == "433") { me += "_"; if (me.size() < 28) send("NICK " + me); }
		else if (k == "PRIVMSG" && a.size() > 1) { if (last.compare(0, 8, "\001ACTION ") == 0) add("* " + from + " " + last.substr(8)); else if (last.empty() || last[0] != 1) add((a[1][0] == '#' ? "" : "(just to you) ") + from + ": " + last); }
		else if (k == "NOTICE") { if (in_room) add("- " + last); } else if (k == "JOIN") { if (from == me) { in_room = true; add("You're in " + last + "."); } else add(from + " came in"); } else if (k == "PART" || k == "QUIT") add(from + " left");
		else if (k == "NICK") { add(from + " is now " + last); if (from == me) me = last; } else if (k == "KICK") { add((a.size() > 2 ? a[2] : "Somebody") + " was kicked out"); if (a.size() > 2 && a[2] == me) in_room = false; } else if (k == "332") add("Topic: " + last); else if (k == "353") add("Here now: " + last); else if (k == "ERROR" || (k.size() == 3 && (k[0] == '4' || k[0] == '5') && k != "422")) add("Server: " + last);
	}
	void typed() { string t = in->value(); if (t.empty()) return; if (!in_room) { add("You're not in a room yet."); return; } if (!t.compare(0, 4, "/me ")) { send("PRIVMSG " + chan + " :\001ACTION " + t.substr(4) + "\001"); add("* " + me + " " + t.substr(4)); } else if (t[0] == '/') { add("The only command here is /me."); return; } else { if (t.size() > 400) t.resize(400); send("PRIVMSG " + chan + " :" + t); add(me + ": " + t); } in->value(""); }
};

// ---------- ssh ----------
struct Remote : App {
	Fl_Input *who, *port; Remote() : App(380, 190, "SSH") {
		Fl_Box *b = new Fl_Box(20, 10, 340, 44, "Log in to another computer"); b->align(FL_ALIGN_LEFT | FL_ALIGN_INSIDE); b->labelfont(THIN); b->labelsize(24); who = new Fl_Input(110, 60, 250, 30, "Computer"); port = new Fl_Input(110, 96, 70, 30, "Port"); for (auto i : {who, port}) { i->labelsize(14); i->textsize(15); } who->value(cfg("ssh").c_str()); port->value("22");
		Flat *f = new Flat(110, 138, 120, 36, "Connect", ACCENT, FL_WHITE); f->callback([](Fl_Widget *w, void *) { ((Remote *)w->window())->go(); }); end(); }
	void go() { string s = who->value(), p = port->value(); if (s.empty() || s[0] == '-' || s.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-@") != string::npos || atoi(p.c_str()) < 1 || atoi(p.c_str()) > 65535) { fl_message("That should look like name@@192.168.1.5"); return; }
		cfg_set("ssh", s); run({"st", "-T", "SSH", "-e", "sh", "-c", "ssh -p \"$1\" \"$2\"; echo; echo \"Press Enter to close this.\"; read -r x", "ssh", std::to_string(atoi(p.c_str())), s}); hide(); }
};

// ---------- tasks: what's open and how much memory it uses ----------
struct Tasks : App {
	Fl_Browser *l; Fl_Box *mem; vector<int> pid; string seen;
	Tasks() : App(420, 360, "Tasks") {
		bar_button(120, "Close it", [this] { kill_it(SIGTERM); }); bar_button(120, "Force it", [this] { if (l->value() && fl_choice("Close it right now?\nAnything not saved in it is lost.", "Cancel", "Force it", 0) == 1) kill_it(SIGKILL); }); bar_end();
		static int cols[] = {290, 0}; l = new Fl_Browser(0, 36, w(), h() - 72); l->type(FL_HOLD_BROWSER); l->box(PAD); l->textsize(15); l->column_widths(cols); l->format_char(0); mem = new Fl_Box(0, h() - 36, w(), 36); mem->box(FL_FLAT_BOX); mem->color(LIGHT); mem->labelsize(14); end(); tick(this); }
	void kill_it(int s) { int i = l->value(); if (i < 1 || i > (int)pid.size()) return; if (kill(pid[i - 1], s)) fl_alert("Couldn't close it."); }
	static string title(const vector<string> &a) { string n = a.empty() ? "" : base(a[0]); static const char *names[][2] = {{"dillo", "Web"}, {"st", "Terminal"}, {"mpg123", "Music (playing)"}, {"dbclient", "SSH"}, {"ssh", "SSH"}}; for (auto &x : names) if (n == x[0]) return x[1];
		if (n != "tiny" || a.size() < 2 || a[1] == "home" || a[1] == "tasks") return ""; string t = a[1]; if (t == "mines") t = "minesweeper"; if (t.compare(0, 4, "play") == 0) t = "music (playing)"; t[0] = toupper(t[0]); if (a.size() > 2 && a[2].size()) t += ": " + base(a[2]); return t; }
	static void tick(void *v) {
		Tasks *t = (Tasks *)v; vector<std::pair<string, int>> r; DIR *d = opendir("/proc"); if (d) { while (dirent *e = readdir(d)) if (isdigit((uchar)e->d_name[0])) { string p = string("/proc/") + e->d_name; struct stat s; if (stat(p.c_str(), &s) || s.st_uid != getuid()) continue; string n = title(split(slurp((p + "/cmdline").c_str()), '\0')); if (n.empty()) continue; auto m = split(slurp((p + "/statm").c_str()), ' '); r.push_back({n + "\t" + nice_size(m.size() > 1 ? atof(m[1].c_str()) * 4096 : 0), atoi(e->d_name)}); } closedir(d); }
		std::sort(r.begin(), r.end()); string now; for (auto &x : r) now += x.first + std::to_string(x.second);
		if (now != t->seen) { int had = t->l->value() ? t->pid[t->l->value() - 1] : 0; t->seen = now; t->l->clear(); t->pid.clear(); for (auto &x : r) { t->l->add(x.first.c_str()); t->pid.push_back(x.second); if (x.second == had) t->l->value(t->pid.size()); } }
		double tot = 0, av = 0; for (auto &x : split(slurp("/proc/meminfo"), '\n')) { if (!x.compare(0, 9, "MemTotal:")) tot = atof(x.c_str() + 9); if (!x.compare(0, 13, "MemAvailable:")) av = atof(x.c_str() + 13); } char b[80]; sprintf(b, "%.0f of %.0f MB of memory used", (tot - av) / 1024, tot / 1024); t->mem->copy_label(b); t->mem->redraw(); Fl::repeat_timeout(2, tick, v); }
};

// ---------- screenshots ----------
static int shoot() { // saves what's on the screen right now
	int w = DisplayWidth(fl_display, fl_screen), h = DisplayHeight(fl_display, fl_screen); XImage *i = XGetImage(fl_display, RootWindow(fl_display, fl_screen), 0, 0, w, h, AllPlanes, ZPixmap); if (!i) return 1; vector<uchar> d(w * h * 3);
	unsigned long m[3] = {fl_visual->red_mask, fl_visual->green_mask, fl_visual->blue_mask}; if (!m[0]) return 1; int sh[3]; unsigned long top[3]; for (int k = 0; k < 3; k++) { sh[k] = __builtin_ctzl(m[k]); top[k] = m[k] >> sh[k]; }
	for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { unsigned long p = XGetPixel(i, x, y); for (int k = 0; k < 3; k++) d[(y * w + x) * 3 + k] = ((p & m[k]) >> sh[k]) * 255 / top[k]; } XDestroyImage(i);
	char n[80]; time_t t = time(0); strftime(n, sizeof n, "screenshot %Y-%m-%d %H%M%S.png", localtime(&t)); bool ok = save_png(string(HOME) + "/" + n, d.data(), w, h); if (ok) fl_message("Saved in My files as\n%s", n); else fl_alert("Couldn't save the screenshot."); return !ok;
}
struct Shot : App { Shot() : App(340, 150, "Screenshot") { Fl_Box *b = new Fl_Box(20, 12, 300, 50, "Saves a picture of the whole screen.\nThe Print Screen key does the same."); b->align(FL_ALIGN_LEFT | FL_ALIGN_INSIDE); b->labelsize(14);
	Flat *f = new Flat(20, 84, 140, 44, "Take it now", ACCENT, FL_WHITE); f->callback([](Fl_Widget *w, void *) { w->window()->hide(); run({"sh", "-c", "sleep 1; tiny shoot"}); }); f = new Flat(170, 84, 140, 44, "In 5 seconds"); f->callback([](Fl_Widget *w, void *) { w->window()->hide(); run({"sh", "-c", "sleep 5; tiny shoot"}); }); end(); } };

struct Apps : Fl_Double_Window {
	Apps() : Fl_Double_Window(608, 388, "Apps") { color(DARK); static const struct { const char *n, *c; unsigned k; int x, y, w; } a[] = {{"Pictures", "pictures", 0x2b6fd6, 0, 0, 2}, {"Paint", "paint", 0xc45a10, 2, 0, 1}, {"Calculator", "calc", 0x5f6368, 3, 0, 1}, {"Sheet", "sheet", 0x2e9b4f, 0, 1, 1}, {"Chat", "chat", 0x6b4bc9, 1, 1, 1}, {"Games", "games", 0xd81e3c, 2, 1, 2}, {"Tasks", "tasks", 0x0f8f8a, 0, 2, 1}, {"SSH", "ssh", 0x45252d, 1, 2, 1}, {"Screenshot", "shot", 0x0f8f8a, 2, 2, 2}};
		for (auto &t : a) { Tile *b = new Tile(t.n, RGB(t.k), {"tiny", t.c}); b->resize(8 + t.x * 150, 8 + t.y * 125, t.w * 150 - 8, 117); } end(); }
};
