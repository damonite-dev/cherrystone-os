// The Cherrystone parts of the tiny version, all in one program:
//   tiny home, files [folder], notes [file], settings [page], music [song], rescue, games, off
// The bigger ones are in sound.h, rescue.h and games.h, and the rest (tiny apps, paint, sheet, ...) in apps.h.
// Anything that needs root is asked for by writing a line to /run/do (see root/usr/bin/doer).
#include <FL/Fl.H>
#include <FL/Fl_Double_Window.H>
#include <FL/Fl_Button.H>
#include <FL/Fl_Box.H>
#include <FL/Fl_Browser.H>
#include <FL/Fl_Input.H>
#include <FL/Fl_Secret_Input.H>
#include <FL/Fl_Text_Editor.H>
#include <FL/Fl_PNG_Image.H>
#include <FL/Fl_GIF_Image.H>
#include <FL/Fl_Pixmap.H>
#include <FL/Fl_Menu_Button.H>
#include <FL/fl_ask.H>
#include <FL/fl_draw.H>
#include <FL/x.H>
#include <FL/filename.H>
#include <string>
#include <vector>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <dirent.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>
#include <climits>
#include <csetjmp>
#include <png.h>
extern "C" {
#include <jpeglib.h>
}
using std::string; using std::vector;

#define RGB(h) fl_rgb_color((h) >> 16 & 255, (h) >> 8 & 255, (h) & 255)
static Fl_Color ACCENT = RGB(0xd81e3c), DARK = RGB(0x22090f); // both can be picked in Settings
static const Fl_Color BLUE = RGB(0x2b6fd6), GREEN = RGB(0x2e9b4f), PURPLE = RGB(0x6b4bc9),
	TEAL = RGB(0x0f8f8a), INK = RGB(0x1a1a1a), DIM = RGB(0x5f6368), LIGHT = RGB(0xf1f3f4);
static const Fl_Font THIN = FL_FREE_FONT, SEMI = FL_FREE_FONT + 1, SYMBOLS = FL_FREE_FONT + 2;
static const char *HOME = "/home/me";

// ---------- small helpers ----------
static string slurp(const char *p) {
	string s; char b[4096]; size_t n; FILE *f = fopen(p, "r"); if (!f) return s;
	while ((n = fread(b, 1, sizeof b, f)) > 0) s.append(b, n);
	fclose(f); return s;
}
static vector<string> split(const string &s, char c) {
	vector<string> v; string t;
	for (char x : s) if (x == c) { v.push_back(t); t.clear(); } else t += x;
	if (!t.empty()) v.push_back(t);
	return v;
}
static void ask_root(const string &line) {
	int fd = open("/run/do", O_WRONLY | O_NONBLOCK);
	if (fd < 0) return;
	string l = line + "\n"; if (write(fd, l.c_str(), l.size()) < 0) {} close(fd);
}
static string hex(const string &s) { string o; char b[3]; for (unsigned char c : s) { sprintf(b, "%02x", c); o += b; } return o; }
static int run(vector<string> a, bool wait = false) {
	vector<char *> v; for (auto &s : a) v.push_back((char *)s.c_str()); v.push_back(0);
	pid_t p = fork();
	if (!p) { if (!wait) setsid(); execvp(v[0], v.data()); _exit(127); }
	int st = 0; if (wait) waitpid(p, &st, 0);
	return st;
}
static bool is_dir(const string &p) { struct stat s; return !stat(p.c_str(), &s) && S_ISDIR(s.st_mode); }
static string base(const string &p) { size_t i = p.rfind('/'); return i == string::npos ? p : p.substr(i + 1); }
static string nice_size(double b) {
	char t[32];
	if (b < 1024) sprintf(t, "%d B", (int)b); else if (b < 1048576) sprintf(t, "%.0f KB", b / 1024);
	else if (b < 1073741824.) sprintf(t, "%.1f MB", b / 1048576); else sprintf(t, "%.1f GB", b / 1073741824.);
	return t;
}

// drives, as doer lists them: name, bytes, usb or disk, mounted folder or -, label
struct Drive { string dev, label, at; double size; bool usb; };
static vector<Drive> drives() {
	vector<Drive> v;
	for (auto &l : split(slurp("/run/drives"), '\n')) {
		auto f = split(l, '\t'); if (f.size() < 5) continue;
		v.push_back({f[0], f[4], f[3] == "-" ? "" : f[3], atof(f[1].c_str()), f[2] == "usb"});
	}
	return v;
}
static string drive_name(const Drive &d) { return (d.label == "-" ? (d.usb ? "USB drive" : "Disk") : d.label) + ", " + nice_size(d.size); }

static string open_drive(const string &dev) { // asks for a drive to be opened, then waits for it. Empty if it can't be read
	for (int n = 0; n < 100; n++) {
		for (auto &d : drives()) if (d.dev == dev && !d.at.empty()) return d.at;
		if (!n) ask_root("mount " + dev);
		usleep(100000); Fl::check();
	}
	fl_alert("Can't read this drive.\nIt might be empty or use a format I don't know."); return "";
}

// what you picked, kept in ~/.tiny/looks as name=value lines
static string cfg(const string &k) { for (auto &l : split(slurp("/home/me/.tiny/looks"), '\n')) if (!l.compare(0, k.size() + 1, k + "=")) return l.substr(k.size() + 1); return ""; }
static void cfg_set(const string &k, const string &v) {
	string o; for (auto &l : split(slurp("/home/me/.tiny/looks"), '\n')) if (l.compare(0, k.size() + 1, k + "=")) o += l + "\n";
	if (v.size()) o += k + "=" + v + "\n";
	mkdir("/home/me/.tiny", 0755); FILE *f = fopen("/home/me/.tiny/looks.new", "w"); if (!f) return;
	bool ok = fwrite(o.data(), 1, o.size(), f) == o.size(); if (fclose(f)) ok = false; if (ok) rename("/home/me/.tiny/looks.new", "/home/me/.tiny/looks");
}
static bool cfg_color(const string &k, unsigned &c) { string s = cfg(k); if (s.size() != 6 || s.find_first_not_of("0123456789abcdef") != string::npos) return false; c = strtoul(s.c_str(), 0, 16); return true; }
static string hex6(unsigned c) { char b[8]; sprintf(b, "%06x", c & 0xffffff); return b; }
static void load_colors() { unsigned c = 0xd81e3c; cfg_color("accent", c); ACCENT = RGB(c); c = 0x22090f; cfg_color("back", c); DARK = RGB(c); }

// ---------- looks ----------
static const Fl_Boxtype PAD = FL_FREE_BOXTYPE;
static void pad_box(int x, int y, int w, int h, Fl_Color c) { fl_rectf(x, y, w, h, c); }
static void line_box(int x, int y, int w, int h, Fl_Color c) { fl_rectf(x, y, w, h, c); fl_color(DIM); fl_rect(x, y, w, h); }
static void button_box(int x, int y, int w, int h, Fl_Color) { fl_rectf(x, y, w, h, RGB(0xe3e6e8)); }
static bool keys = false; // show where the keyboard is only once somebody uses it
static int watch_keys(int e, Fl_Window *w) {
	bool k = e == FL_KEYBOARD || e == FL_KEYDOWN || e == FL_SHORTCUT, m = e == FL_PUSH;
	if ((k && !keys) || (m && keys)) { keys = k; if (w) w->redraw(); }
	return Fl::handle_(e, w);
}
class Flat : public Fl_Button { // a flat button. Text on a color, nothing else
public:
	Flat(int x, int y, int w, int h, const char *l, Fl_Color c = LIGHT, Fl_Color t = INK) : Fl_Button(x, y, w, h, l) {
		box(FL_FLAT_BOX); down_box(FL_FLAT_BOX); color(c); selection_color(c); labelcolor(t); labelsize(14);
	}
	void draw() {
		Fl_Color c = value() ? fl_color_average(color(), FL_BLACK, .8f) : color();
		fl_rectf(x(), y(), w(), h(), c); draw_label();
		if (keys && Fl::focus() == this) { fl_color(labelcolor()); fl_rect(x() + 2, y() + 2, w() - 4, h() - 4); }
	}
};
static void boxes() { // has to come after the first window, which resets these
	Fl::set_color(FL_SELECTION_COLOR, ACCENT);
	Fl::set_boxtype(PAD, pad_box, 9, 6, 11, 12);
	Fl::set_boxtype(FL_UP_BOX, button_box, 1, 1, 2, 2); Fl::set_boxtype(FL_DOWN_BOX, line_box, 5, 1, 10, 2);
	Fl::set_boxtype(FL_THIN_UP_BOX, button_box, 1, 1, 2, 2); Fl::set_boxtype(FL_THIN_DOWN_BOX, line_box, 1, 1, 2, 2);
}
static void looks() {
	Fl::set_boxtype(PAD, pad_box, 9, 6, 11, 12);

	Fl::set_font(FL_HELVETICA, " Selawik"); Fl::set_font(FL_HELVETICA_BOLD, " Selawik Semibold");
	Fl::set_font(THIN, " Selawik Light"); Fl::set_font(SEMI, " Selawik Semibold"); Fl::set_font(SYMBOLS, " DejaVu Sans");
	Fl::set_font(FL_COURIER, " DejaVu Sans Mono");
	Fl::background(255, 255, 255); Fl::background2(255, 255, 255); Fl::foreground(0x1a, 0x1a, 0x1a);
	Fl::set_color(FL_SELECTION_COLOR, ACCENT);
	Fl::scrollbar_size(16); FL_NORMAL_SIZE = 14;
	fl_message_font(FL_HELVETICA, 14); fl_message_title_default("Cherrystone"); fl_message_hotspot(0);
	fl_message_icon()->box(FL_NO_BOX); fl_message_icon()->labelfont(THIN); fl_message_icon()->labelcolor(ACCENT);
	fl_ok = "OK"; fl_cancel = "Cancel"; fl_yes = "Yes"; fl_no = "No";
}
static int jwmrc(bool now) { // window bars in your colors. JWM reads ~/.jwmrc instead of the one in /etc
	uchar r, g, b; string s = slurp("/etc/system.jwmrc"); auto swap = [&](const char *from, Fl_Color c) { Fl::get_color(c, r, g, b); string to = "#" + hex6(r << 16 | g << 8 | b); for (size_t i = 0; (i = s.find(from, i)) != string::npos; i += to.size()) s.replace(i, 7, to); };
	if (cfg("accent").size()) { swap("#b01530", fl_color_average(ACCENT, FL_BLACK, .8f)); swap("#d81e3c", ACCENT); }
	if (cfg("back").size()) { swap("#160509", fl_color_average(DARK, FL_BLACK, DARK == RGB(0xd9dce0) ? .25f : .65f)); swap("#22090f", DARK); }
	FILE *f = fopen("/home/me/.jwmrc", "w"); if (f) { fwrite(s.data(), 1, s.size(), f); fclose(f); }
	return now ? run({"jwm", "-restart"}, true) : 0;
}

// a picture, big enough to fill w by h and cut to fit. Big photos get shrunk while they're read, so they don't eat the memory
struct JErr { struct jpeg_error_mgr m; jmp_buf back; };
static Fl_RGB_Image *load_picture(const string &p, int w, int h, bool whole = false) { // whole: all of it, with nothing cut off and never bigger than it is
	uchar head[24] = {0}; FILE *f = fopen(p.c_str(), "rb"); if (!f) return 0; if (fread(head, 1, 24, f) < 24) { fclose(f); return 0; } rewind(f);
	Fl_Image *im = 0; 
	if (head[0] == 0xff && head[1] == 0xd8) {
		static struct jpeg_decompress_struct j; static uchar *px; static JErr e; px = 0; j.err = jpeg_std_error(&e.m); e.m.error_exit = [](j_common_ptr c) { longjmp(((JErr *)c->err)->back, 1); }; e.m.output_message = [](j_common_ptr) {};
		if (setjmp(e.back)) { jpeg_destroy_decompress(&j); free(px); fclose(f); return 0; }
		jpeg_create_decompress(&j); jpeg_stdio_src(&j, f); jpeg_read_header(&j, TRUE); j.out_color_space = JCS_RGB; j.scale_num = 1; j.scale_denom = 1;
		while (j.scale_denom < 8 && (int)j.image_width / (int)(j.scale_denom * 2) >= w && (int)j.image_height / (int)(j.scale_denom * 2) >= h) j.scale_denom *= 2;
		jpeg_start_decompress(&j); size_t row = j.output_width * 3; px = (uchar *)malloc(row * j.output_height); if (!px) longjmp(e.back, 1);
		while (j.output_scanline < j.output_height) { JSAMPROW r = px + row * j.output_scanline; jpeg_read_scanlines(&j, &r, 1); }
		Fl_RGB_Image *r = new Fl_RGB_Image(px, j.output_width, j.output_height, 3); r->alloc_array = 1; im = r; jpeg_finish_decompress(&j); jpeg_destroy_decompress(&j);
	} else if (!memcmp(head, "\x89PNG", 4)) { double a = (head[16] << 24 | head[17] << 16 | head[18] << 8 | head[19]), b = (head[20] << 24 | head[21] << 16 | head[22] << 8 | head[23]); if (a > 0 && b > 0 && a * b < 6e6) im = new Fl_PNG_Image(p.c_str()); }
	else if (!memcmp(head, "GIF", 3)) im = new Fl_GIF_Image(p.c_str());
	fclose(f); if (!im || im->w() < 1 || im->h() < 1) { delete im; return 0; }
	double z = std::max((double)w / im->w(), (double)h / im->h()); Fl_RGB_Image *rgb = im->d() ? (Fl_RGB_Image *)im : new Fl_RGB_Image((Fl_Pixmap *)im);
	int d = rgb->d(), ld = rgb->ld() ? rgb->ld() : rgb->w() * d, ox = (rgb->w() - w / z) / 2, oy = (rgb->h() - h / z) / 2; const uchar *src = rgb->array;
	if (whole) { z = std::min(1., std::min((double)w / im->w(), (double)h / im->h())); w = std::max(1, (int)(rgb->w() * z)); h = std::max(1, (int)(rgb->h() * z)); ox = oy = 0; }
	 uchar *out = new uchar[w * h * 3], bg[3]; Fl::get_color(DARK, bg[0], bg[1], bg[2]);
	for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
		const uchar *q = src + std::min(rgb->h() - 1, (int)(oy + y / z)) * ld + std::min(rgb->w() - 1, (int)(ox + x / z)) * d; uchar *o = out + (y * w + x) * 3; int al = d == 4 ? q[3] : d == 2 ? q[1] : 255;
		for (int c = 0; c < 3; c++) o[c] = (q[d > 2 ? c : 0] * al + bg[c] * (255 - al)) / 255; }
	delete rgb; if ((Fl_Image *)rgb != im) delete im;
	Fl_RGB_Image *r = new Fl_RGB_Image(out, w, h, 3); r->alloc_array = 1; return r;
}
static int screen_h() { return DisplayHeight(fl_display, fl_screen) - 34; } // without the bar at the bottom. Fl::h() can be either
static void place(Fl_Window *w) { int y = (screen_h() - w->h()) / 2; w->position((Fl::w() - w->w()) / 2, y > 26 ? y : 26); }

// ---------- home: the desktop is a grid of tiles ----------
struct Tile : Fl_Button {
	string sub; vector<string> cmd; int px = 0, py = 0; bool moving = false; void (*dropped)(Tile *, int, int) = 0; void (*menu)(Tile *) = 0;
	Tile(const char *l, Fl_Color c, vector<string> k) : Fl_Button(0, 0, 10, 10, l), cmd(k) {
		tint(c); callback([](Fl_Widget *w, void *) { run(((Tile *)w)->cmd); });
	}
	void tint(Fl_Color c) { color(c); labelcolor(c == LIGHT ? INK : FL_WHITE); }
	void draw() {
		fl_rectf(x(), y(), w(), h(), value() ? fl_color_average(color(), FL_BLACK, .8f) : color());
		fl_color(labelcolor());
		int big = h() > 220 ? 44 : h() > 90 && w() > 124 ? 22 : 18, b = y() + h() - 14;
		if (!sub.empty()) { fl_font(FL_HELVETICA, 13); fl_draw(sub.c_str(), x() + 14, b); b -= 19; }
		fl_font(big > 30 ? THIN : FL_HELVETICA, big); fl_draw(label(), x() + 13, b);
		if (moving || (keys && Fl::focus() == this)) fl_rect(x() + 3, y() + 3, w() - 6, h() - 6);
	}
	int handle(int e) {
		if (dropped) { // on the home page a tile can be dragged onto another one, and a right click changes its color
			if (e == FL_PUSH && Fl::event_button() == FL_RIGHT_MOUSE) { menu(this); return 1; }
			if (e == FL_PUSH) { px = Fl::event_x(); py = Fl::event_y(); moving = false; }
			if (e == FL_DRAG && (moving || abs(Fl::event_x() - px) + abs(Fl::event_y() - py) > 12)) { if (!moving) { moving = true; value(0); window()->cursor(FL_CURSOR_MOVE); redraw(); } return 1; }
			if (e == FL_RELEASE && moving) { moving = false; window()->cursor(FL_CURSOR_DEFAULT); redraw(); dropped(this, Fl::event_x(), Fl::event_y()); return 1; }
		}
		return Fl_Button::handle(e);
	}
};
static const struct { const char *name; unsigned c; } tile_colors[] = {{"Cherry", 0xd81e3c}, {"Blue", 0x2b6fd6}, {"Green", 0x2e9b4f}, {"Teal", 0x0f8f8a}, {"Purple", 0x6b4bc9}, {"Orange", 0xc45a10}, {"Dark", 0x45252d}, {"Gray", 0x5f6368}, {"Light", 0xf1f3f4}};
struct Home : Fl_Double_Window {
	Tile *net; string hello, date; Fl_PNG_Image stony{"/usr/share/tiny/stony.png"}; Fl_Image *wall = 0; time_t seen = 0; Fl_Color text = FL_WHITE;
	vector<Tile *> t; vector<unsigned> first; // in the order they were made
	Home() : Fl_Double_Window(0, 0, Fl::w(), screen_h(), "home") {
		xclass("tinyhome"); border(0); net = 0;
		add("Web", 0xd81e3c, {"web"}); add("Files", 0x2b6fd6, {"tiny", "files"}); add("Notes", 0x2e9b4f, {"tiny", "notes"}); add("Music", 0x0f8f8a, {"tiny", "music"});
		add("Apps", 0xc45a10, {"tiny", "apps"}); add("Settings", 0x6b4bc9, {"tiny", "settings"}); net = add("Internet", 0x0f8f8a, {"tiny", "settings", "internet"});
		add("Terminal", 0x45252d, {"st", "-T", "Terminal"}); add("Rescue", 0x2b6fd6, {"tiny", "rescue"}); add("Turn off", 0xf1f3f4, {"tiny", "off"});
		end(); looks_changed(); tick(this);
	}
	Tile *add(const char *l, unsigned c, vector<string> k) {
		Tile *x = new Tile(l, RGB(c), k); t.push_back(x); first.push_back(c);
		x->dropped = [](Tile *a, int X, int Y) { ((Home *)a->window())->swap(a, X, Y); }; x->menu = [](Tile *a) { ((Home *)a->window())->pick_color(a); }; return x; }
	vector<Tile *> order() { // the saved order, then anything it doesn't mention
		vector<Tile *> o; for (auto &n : split(cfg("tiles"), ',')) for (auto x : t) if (n == x->label() && std::find(o.begin(), o.end(), x) == o.end()) o.push_back(x);
		for (auto x : t) if (std::find(o.begin(), o.end(), x) == o.end()) o.push_back(x);
		return o;
	}
	void lay() {
		static const int spot[10][4] = {{0, 0, 2, 2}, {2, 0, 1, 1}, {3, 0, 1, 1}, {4, 0, 1, 1}, {2, 1, 1, 1}, {3, 1, 2, 1}, {0, 2, 2, 1}, {2, 2, 1, 1}, {3, 2, 1, 1}, {4, 2, 1, 1}};
		int g = 8, W = std::min(w() - 48, 940), top = h() > 520 ? 104 : 78, H = std::min(h() - top - 24, W * 10 / 16), X = (w() - W) / 2, cw = (W - 4 * g) / 5, ch = (H - 2 * g) / 3, i = 0;
		for (auto x : order()) { const int *q = spot[i++]; x->resize(X + q[0] * (cw + g), top + q[1] * (ch + g), q[2] * cw + (q[2] - 1) * g, q[3] * ch + (q[3] - 1) * g); }
		left = X; high = top; right = X + 5 * cw + 4 * g;
	}
	int left = 0, high = 0, right = 0;
	void swap(Tile *a, int X, int Y) {
		vector<Tile *> o = order(); int i = std::find(o.begin(), o.end(), a) - o.begin(); 
		for (size_t j = 0; j < o.size(); j++) if (o[j] != a && X >= o[j]->x() && X < o[j]->x() + o[j]->w() && Y >= o[j]->y() && Y < o[j]->y() + o[j]->h()) {
			std::swap(o[i], o[j]); string s; for (auto x : o) s += (s.empty() ? "" : ",") + string(x->label()); cfg_set("tiles", s); looks_changed(); return; }
	}
	void pick_color(Tile *a) {
		static Fl_Menu_Item m[11]; int n = 0; for (auto &c : tile_colors) { m[n] = Fl_Menu_Item(); m[n].text = c.name; m[n].labelsize_ = 15; n++; } m[n] = Fl_Menu_Item();
		const Fl_Menu_Item *r = m->popup(Fl::event_x(), Fl::event_y()); if (r) { cfg_set(string("color.") + a->label(), hex6(tile_colors[r - m].c)); looks_changed(); }
	}
	void looks_changed() {
		struct stat s; seen = stat("/home/me/.tiny/looks", &s) ? 0 : s.st_mtime;
		load_colors(); color(DARK); unsigned c; for (size_t i = 0; i < t.size(); i++) { c = first[i]; if (!cfg_color(string("color.") + t[i]->label(), c) && !i) t[i]->tint(ACCENT); else t[i]->tint(RGB(c)); }
		static string had; string p = cfg("picture"); if (p != had) { had = p; delete wall; wall = p.empty() ? 0 : load_picture(p, w(), h()); }
		uchar r, g, b; Fl::get_color(DARK, r, g, b); text = !wall && r * 3 + g * 6 + b > 1500 ? INK : FL_WHITE;
		lay(); redraw();
	}
	static void tick(void *v) {
		Home *h = (Home *)v; time_t t = time(0); struct tm *m = localtime(&t); char b[64];
		string hi = m->tm_hour < 5 ? "Good night" : m->tm_hour < 12 ? "Good morning" : m->tm_hour < 18 ? "Good afternoon" : "Good evening";
		strftime(b, sizeof b, "%A, %B %e", m);
		string n = slurp("/run/net"); while (!n.empty() && n.back() == '\n') n.pop_back();
		if (n.empty()) n = "not connected";
		if (hi != h->hello || b != h->date) { h->hello = hi; h->date = b; h->redraw(); }
		if (n != h->net->sub) { h->net->sub = n; h->net->redraw(); }
		struct stat s; if ((stat("/home/me/.tiny/looks", &s) ? 0 : s.st_mtime) != h->seen) h->looks_changed();
		while (waitpid(-1, 0, WNOHANG) > 0) {}
		Fl::repeat_timeout(2, tick, v);
	}
	void draw() {
		if (damage() & ~FL_DAMAGE_CHILD) {
			fl_rectf(0, 0, w(), h(), DARK); if (wall) wall->draw(0, 0);
			for (auto x : t) draw_child(*x);
			int x = left - 2, y = high;
			if (y > 90) stony.draw(right - stony.w() - 14, y - stony.h() + 1); // he stands on the tiles
			fl_color(text); fl_font(THIN, y > 90 ? 42 : 32); fl_draw(hello.c_str(), x, y - 40);
			fl_font(FL_HELVETICA, 14); fl_draw(date.c_str(), x + 2, y - 16);
		} else for (auto x : t) update_child(*x);
	}
	int handle(int e) { if (e == FL_SHORTCUT && Fl::event_key() == FL_Escape) return 1; return Fl_Double_Window::handle(e); }
};

#include "games.h"
#include "sound.h"
#include "rescue.h"
#include "apps.h"

// ---------- files ----------
struct Files : Fl_Double_Window {
	Fl_Browser *list, *side; Fl_Box *where; string dir, clip; bool cut = false;
	vector<string> names, places; vector<Drive> ds;
	static int cols[3];
	Files(string d) : Fl_Double_Window(620, 410, "Files") {
		where = new Fl_Box(147, 0, 470, 40); where->align(FL_ALIGN_LEFT | FL_ALIGN_INSIDE | FL_ALIGN_CLIP); where->labelsize(18); where->labelfont(THIN);
		side = new Fl_Browser(0, 40, 140, 330); side->type(FL_HOLD_BROWSER); side->box(PAD); side->has_scrollbar(Fl_Browser_::VERTICAL); side->color(LIGHT); side->textsize(14);
		side->callback([](Fl_Widget *, void *v) { ((Files *)v)->go_place(); }, this);
		new Fl_Box(FL_FLAT_BOX, 0, 0, 140, 40, "");
		child(children() - 1)->color(LIGHT);
		list = new Fl_Browser(140, 40, 480, 330); list->type(FL_HOLD_BROWSER); list->box(PAD); list->textsize(14); list->column_widths(cols); list->column_char('\t'); list->format_char(0);
		list->callback([](Fl_Widget *, void *v) { if (Fl::event_clicks() || Fl::event_key() == FL_Enter) { Fl::event_clicks(0); ((Files *)v)->open(); } }, this);
		list->when(FL_WHEN_RELEASE | FL_WHEN_ENTER_KEY | FL_WHEN_NOT_CHANGED);
		int x = 0; auto b = [&](const char *l, int w, void (*f)(Files *)) {
			Flat *k = new Flat(x, 370, w, 40, l); x += w; k->callback([](Fl_Widget *w, void *p) { ((void (*)(Files *))p)((Files *)w->window()); }, (void *)f); };
		b("Up", 56, [](Files *f) { f->up(); }); b("Open", 66, [](Files *f) { f->open(); });
		b("New folder", 98, [](Files *f) { const char *n = fl_input("Name for the new folder:"); if (n && *n && !strchr(n, '/')) { if (mkdir((f->dir + "/" + n).c_str(), 0755)) f->oops(); f->load(); } });
		b("Rename", 82, [](Files *f) { string s = f->sel(); if (s.empty()) return; const char *n = fl_input("New name:", base(s).c_str());
			if (n && *n && !strchr(n, '/')) { string to = f->dir + "/" + n; if (!access(to.c_str(), F_OK)) fl_alert("There's already something with that name."); else if (rename(s.c_str(), to.c_str())) f->oops(); f->load(); } });
		b("Copy", 66, [](Files *f) { f->clip = f->sel(); f->cut = false; f->say(); }); b("Move", 66, [](Files *f) { f->clip = f->sel(); f->cut = true; f->say(); });
		b("Paste", 66, [](Files *f) { f->paste(); }); b("Delete", 120, [](Files *f) { f->del(); });
		resizable(list); size_range(560, 300); end();
		dir = d; load(); ask_root("drives"); Fl::add_timeout(.6, [](void *v) { ((Files *)v)->watch(); }, this);
	}
	void watch() { static string last = "?"; string n = slurp("/run/drives"); if (n != last) { last = n; load_side(); } Fl::repeat_timeout(2, [](void *v) { ((Files *)v)->watch(); }, this); }
	void oops() { fl_alert("That didn't work: %s.", strerror(errno)); }
	void say() { if (!clip.empty()) { static string s; s = base(clip) + (cut ? ": open a folder and press Paste to move it" : ": open a folder and press Paste"); where->copy_label(s.c_str()); redraw(); } }
	string sel() { int i = list->value(); return i > 0 && i <= (int)names.size() ? dir + "/" + names[i - 1] : ""; }
	void load_side() {
		ds = drives(); side->clear(); places = {HOME}; side->add("My files");
		for (auto &d : ds) { places.push_back(d.at); side->add(drive_name(d).c_str()); }
	}
	void go_place() {
		int i = side->value(); if (i < 1) return;
		if (i > 1) {
			Drive d = ds[i - 2];
			if (d.at.empty()) { d.at = open_drive(d.dev); if (d.at.empty()) return; load_side(); }
			dir = d.at;
		} else dir = HOME;
		load();
	}
	void load() {
		names.clear(); list->clear(); vector<string> f;
		DIR *d = opendir(dir.c_str());
		if (d) { while (dirent *e = readdir(d)) if (e->d_name[0] != '.') (is_dir(dir + "/" + e->d_name) ? names : f).push_back(e->d_name); closedir(d); }
		auto lt = [](const string &a, const string &b) { return strcasecmp(a.c_str(), b.c_str()) < 0; };
		std::sort(names.begin(), names.end(), lt); std::sort(f.begin(), f.end(), lt);
		size_t nd = names.size(); names.insert(names.end(), f.begin(), f.end());
		for (size_t i = 0; i < names.size(); i++) {
			struct stat s; string z = "folder"; if (i >= nd && !stat((dir + "/" + names[i]).c_str(), &s)) z = nice_size(s.st_size);
			list->add((names[i] + "\t" + z).c_str());
		}
		string t = dir.compare(0, strlen(HOME), HOME) ? dir.compare(0, 5, "/mnt/") ? dir : drive_title() : "My files" + dir.substr(strlen(HOME));
		if (!d) t += "  (can't open this folder)"; else if (access(dir.c_str(), W_OK)) t += "  (read only)";
		where->copy_label(t.c_str()); redraw();
	}
	string drive_title() { // "sda1/photos" isn't much help, so use the drive's name
		for (auto &d : drives()) if (!d.at.empty() && (dir + "/").compare(0, d.at.size() + 1, d.at + "/") == 0) return drive_name(d) + dir.substr(d.at.size());
		return dir.substr(5);
	}
	void up() { if (dir == HOME || (dir.compare(0, 5, "/mnt/") == 0 && dir.find('/', 5) == string::npos)) return; size_t i = dir.rfind('/'); if (i) { dir = dir.substr(0, i); load(); } }
	void open() {
		string s = sel(); if (s.empty()) return;
		if (is_dir(s)) { dir = s; load(); return; }
		string e = fl_filename_ext(s.c_str()); for (auto &c : e) c = tolower(c);
		if (e == ".html" || e == ".htm" || e == ".svg") run({"web", "file:" + s});
		else if (is_pic(s)) run({"tiny", "pictures", s});
		else if (e == ".csv") run({"tiny", "sheet", s});
		else if (Music::song(s)) run({"tiny", "music", s});
		else if (e == "" || e == ".txt" || e == ".ini" || e == ".log" || e == ".md" || e == ".cfg" || e == ".bat" || e == ".sh") run({"tiny", "notes", s});
		else fl_message("There's nothing here that opens %s files.\nYou can still copy it to a USB drive.", e.c_str());
	}
	void paste() {
		if (clip.empty()) { fl_message("Pick a file and press Copy or Move first."); return; }
		string to = dir + "/" + base(clip); if ((to + "/").compare(0, clip.size() + 1, clip + "/") == 0) { fl_message("It's already in here."); return; }
		if (!access(to.c_str(), F_OK)) { fl_alert("There's already something called %s in here.", base(clip).c_str()); return; }
		cursor(FL_CURSOR_WAIT); where->label("Copying..."); redraw(); Fl::check(); Fl::flush();
		int r = cut ? run({"mv", clip, to}, true) : run({"cp", "-r", clip, to}, true); sync(); cursor(FL_CURSOR_DEFAULT);
		if (r) fl_alert("That didn't fully work.\nThe drive might be full or read only."); else if (cut) clip = "";
		load();
	}
	void del() { string s = sel(); if (s.empty()) return;
		if (fl_choice("Delete %s?\nThere's no trash can, so it's gone for good.", "Cancel", "Delete", 0, base(s).c_str()) == 1) { if (run({"rm", "-rf", s}, true)) fl_alert("Couldn't delete it."); load(); } }
};
int Files::cols[3] = {350, 90, 0};

// ---------- notes ----------
struct Notes : Fl_Double_Window {
	Fl_Text_Editor *ed; Fl_Text_Buffer buf; string path; bool dirty = false;
	Notes(string p) : Fl_Double_Window(560, 400, "Notes") {
		Flat *b = new Flat(0, 0, 70, 36, "New"); b->callback([](Fl_Widget *, void *v) { Notes *n = (Notes *)v; if (n->sure()) { n->buf.text(""); n->path = ""; n->dirty = false; n->name(); } }, this);
		b = new Flat(70, 0, 70, 36, "Save"); b->shortcut(FL_CTRL + 's'); b->callback([](Fl_Widget *, void *v) { ((Notes *)v)->save(); }, this);
		Fl_Box *f = new Fl_Box(FL_FLAT_BOX, 140, 0, 420, 36, ""); f->color(LIGHT);
		ed = new Fl_Text_Editor(0, 36, 560, 364); ed->box(PAD); ed->buffer(buf); ed->textfont(FL_HELVETICA); ed->textsize(16); ed->wrap_mode(Fl_Text_Display::WRAP_AT_BOUNDS, 0);
		ed->cursor_color(ACCENT); resizable(ed); end(); ed->take_focus();
		if (!p.empty()) { path = p; if (buf.loadfile(p.c_str())) { fl_alert("Couldn't open that file."); path = ""; } }
		buf.add_modify_callback([](int, int i, int d, int, const char *, void *v) { if (i || d) { Notes *n = (Notes *)v; if (!n->dirty) { n->dirty = true; n->name(); } } }, this);
		name(); callback([](Fl_Widget *, void *v) { if (Fl::event() == FL_SHORTCUT) return; if (((Notes *)v)->sure()) exit(0); }, this);
	}
	void name() { copy_label(((path.empty() ? "New note" : base(path)) + (dirty ? " (not saved)" : "")).c_str()); }
	bool sure() { if (!dirty) return true; int c = fl_choice("Save this note first?", "Cancel", "Save", "Don't save"); return c == 2 || (c == 1 && save()); }
	bool save() {
		string to = path;
		if (to.empty()) {
			const char *n = fl_input("Name for this note:", "note.txt"); if (!n || !*n || strchr(n, '/')) return false;
			to = string(HOME) + "/" + n; if (to.find('.', to.rfind('/')) == string::npos) to += ".txt";
			if (!access(to.c_str(), F_OK) && !fl_choice("%s is already there. Replace it?", "Cancel", "Replace", 0, base(to).c_str())) return false;
		}
		if (buf.savefile(to.c_str())) { fl_alert("Couldn't save it. The drive might be full or read only."); return false; }
		sync(); path = to; dirty = false; name(); return true;
	}
};

// ---------- settings ----------
struct Zone { const char *name, *tz; };
static const Zone zones[] = {{"Pacific (Los Angeles)", "PST8PDT,M3.2.0,M11.1.0"}, {"Mountain (Denver)", "MST7MDT,M3.2.0,M11.1.0"}, {"Arizona", "MST7"}, {"Central (Chicago)", "CST6CDT,M3.2.0,M11.1.0"},
	{"Eastern (New York)", "EST5EDT,M3.2.0,M11.1.0"}, {"Alaska", "AKST9AKDT,M3.2.0,M11.1.0"}, {"Hawaii", "HST10"}, {"Brazil (Sao Paulo)", "BRT3"}, {"UTC", "UTC0"}, {"UK (London)", "GMT0BST,M3.5.0/1,M10.5.0"},
	{"Central Europe (Berlin, Paris)", "CET-1CEST,M3.5.0,M10.5.0/3"}, {"Eastern Europe (Athens, Kyiv)", "EET-2EEST,M3.5.0/3,M10.5.0/4"}, {"Moscow", "MSK-3"}, {"India", "IST-5:30"}, {"China", "CST-8"}, {"Japan", "JST-9"}, {"Sydney", "AEST-10AEDT,M10.1.0,M4.1.0/3"}};
struct Settings : Fl_Double_Window {
	enum { PAGES = 7 }; Fl_Group *pages[PAGES]; Flat *nav[PAGES]; Fl_Box *net; Fl_Browser *wifi, *keep, *tz, *scr, *pics, *disk; Fl_Box *inst; Flat *upd; string seen, seen2 = "?"; vector<string> pic, dk; vector<bool> ours;
	vector<string> ssid; vector<bool> locked; vector<Drive> kd;
	Fl_Box *text(int x, int y, int w, int h, const char *l, int size = 14, Fl_Font f = FL_HELVETICA, Fl_Color c = INK) {
		Fl_Box *b = new Fl_Box(x, y, w, h); b->copy_label(l); b->align(FL_ALIGN_LEFT | FL_ALIGN_TOP | FL_ALIGN_INSIDE | FL_ALIGN_WRAP); b->labelsize(size); b->labelfont(f); b->labelcolor(c); return b; }
	Fl_Browser *pick(int y, int h) { Fl_Browser *b = new Fl_Browser(170, y, 420, h); b->type(FL_HOLD_BROWSER); b->box(PAD); b->color(LIGHT); b->textsize(15); b->format_char(0); return b; }
	Flat *go(int y, const char *l, Fl_Callback *f, int x = 170, int w = 150) { Flat *b = new Flat(x, y, w, 34, l, ACCENT, FL_WHITE); b->callback(f, this); return b; }
	void show_page(int n) { for (int i = 0; i < PAGES; i++) { i == n ? pages[i]->show() : pages[i]->hide(); nav[i]->color(i == n ? ACCENT : LIGHT); nav[i]->labelcolor(i == n ? FL_WHITE : INK); } redraw(); }
	Settings(string p) : Fl_Double_Window(610, 410, "Settings") {
		static const char *t[] = {"Internet", "Screen", "Time", "Looks", "Keep my files", "Install", "About"};
		Fl_Box *bg = new Fl_Box(FL_FLAT_BOX, 0, 0, 150, 410, ""); bg->color(LIGHT);
		for (int i = 0; i < PAGES; i++) { nav[i] = new Flat(0, i * 42, 150, 42, ""); nav[i]->copy_label((string("   ") + t[i]).c_str()); nav[i]->align(FL_ALIGN_LEFT | FL_ALIGN_INSIDE); nav[i]->labelsize(15);
			nav[i]->callback([](Fl_Widget *w, void *v) { ((Settings *)w->window())->show_page((int)(long)v); }, (void *)(long)i); }
		for (int i = 0; i < PAGES; i++) { pages[i] = new Fl_Group(150, 0, 460, 410); text(170, 10, 420, 44, t[i], 30, THIN); page(i); pages[i]->end(); }
		end(); int n = 0; for (int i = 0; i < PAGES; i++) { string s = t[i]; for (auto &c : s) c = tolower(c); if (!p.empty() && s.compare(0, p.size(), p) == 0) n = i; }
		show_page(n); ask_root("drives"); ask_root("disks"); ask_root("scan"); tick(this);
	}
	void page(int i) {
		if (i == 0) {
			net = text(170, 58, 420, 40, ""); text(170, 100, 420, 24, "Wi-Fi networks. A network cable connects by itself.", 14, FL_HELVETICA, DIM);
			wifi = pick(126, 220);
			go(360, "Connect", [](Fl_Widget *, void *v) { ((Settings *)v)->join(); });
			go(360, "Look again", [](Fl_Widget *, void *) { ask_root("scan"); }, 330)->color(DIM);
		} else if (i == 1) {
			text(170, 58, 420, 40, "If the picture goes black after a change, wait 15 seconds and it goes back.", 14, FL_HELVETICA, DIM);
			scr = pick(104, 240);
			for (auto &l : split(slurp("/run/modes"), '\n')) scr->add(l.c_str());
			go(360, "Use this size", [](Fl_Widget *, void *v) { Settings *s = (Settings *)v; const char *t = s->scr->text(s->scr->value()); if (t && fl_choice("This closes everything that's open.\nSave your notes first.", "Cancel", "Change it", 0) == 1) ask_root(string("screen ") + t); });
		} else if (i == 2) {
			text(170, 58, 420, 24, "The clock sets itself when there's internet. Pick where you are:", 14, FL_HELVETICA, DIM);
			tz = pick(88, 256); string now = slurp("/run/tz"); int n = 0;
			for (auto &z : zones) { tz->add(z.name); n++; if (now.compare(0, now.find('\n'), z.tz) == 0) tz->select(n); }
			go(360, "Use this one", [](Fl_Widget *, void *v) { int n = ((Settings *)v)->tz->value(); if (n && fl_choice("The desktop has to restart for this.\nSave your notes first.", "Cancel", "Restart it", 0) == 1) ask_root(string("tz ") + zones[n - 1].tz); });
		} else if (i == 3) {
			text(170, 58, 420, 20, "Main color", 14, SEMI); swatches(80, "accent", {0xd81e3c, 0x2b6fd6, 0x2e9b4f, 0x0f8f8a, 0x6b4bc9, 0xb04a0a, 0x5f6368});
			text(170, 122, 420, 20, "Background", 14, SEMI); swatches(144, "back", {0x22090f, 0x0d1b33, 0x0c2a1a, 0x083034, 0x1f1538, 0x26272b, 0xd9dce0});
			text(170, 186, 420, 20, "Or a picture from My files", 14, SEMI); pics = pick(208, 96); pics->add("No picture"); pic = {""}; find_pics(HOME, 3);
			string now = cfg("picture"); for (size_t n = 0; n < pic.size(); n++) if (pic[n] == now) pics->value(n + 1);
			pics->callback([](Fl_Widget *, void *v) { Settings *s = (Settings *)v; int n = s->pics->value(); if (n > 0) cfg_set("picture", s->pic[n - 1]); }, this);
			text(170, 314, 420, 40, "On the home page, drag a tile onto another one to swap them. Right-click a tile to change its color.", 14, FL_HELVETICA, DIM);
			go(360, "Put it all back", [](Fl_Widget *, void *v) { if (fl_choice("Put the colors and tiles back how they were?", "Cancel", "Put them back", 0) != 1) return; for (auto &l : split(slurp("/home/me/.tiny/looks"), '\n')) if (l.compare(0, 5, "best.") && l.compare(0, 5, "chat.") && l.compare(0, 4, "ssh=") && l.compare(0, 6, "mines=")) cfg_set(l.substr(0, l.find('=')), ""); ((Settings *)v)->pics->value(1); run({"tiny", "jwmrc", "now"}); })->color(DIM);
		} else if (i == 4) {
			text(170, 58, 420, 62, "Right now everything you save is gone when you turn off the computer. Pick a USB drive and I'll make a folder called cherrystone on it and keep your files there. Nothing else on the drive is touched.", 14, FL_HELVETICA, DIM);
			keep = pick(130, 214);
			go(360, "Keep them here", [](Fl_Widget *, void *v) { Settings *s = (Settings *)v; int n = s->keep->value(); if (n < 1 || n > (int)s->kd.size()) return; 
				if (!access("/run/kept", F_OK)) { fl_message("Your files are already being kept on a drive."); return; }
				ask_root("keep " + s->kd[n - 1].dev);
				for (int i = 0; i < 300 && access("/run/kept", F_OK); i++) { usleep(100000); Fl::check(); if (slurp("/run/keep.failed").size()) break; }
				if (access("/run/kept", F_OK)) fl_alert("That didn't work, so nothing changed.\nThe drive might be full or locked.");
				else fl_message("OK. When this drive is plugged in at the start, your files\ncome back by themselves.\n\nTurn off the computer before you pull the drive out."); });
		} else if (i == 5) {
			text(170, 58, 420, 62, "Puts Cherrystone on this computer's hard disk, so it starts without the CD and keeps your files. It takes the whole disk. Windows and everything else on it gets erased.", 14, FL_HELVETICA, DIM);
			disk = pick(130, 110); disk->callback([](Fl_Widget *, void *v) { ((Settings *)v)->which(); }, this);
			inst = text(170, 250, 420, 100, "", 15);
			go(360, "Erase and install", [](Fl_Widget *, void *v) { ((Settings *)v)->install(false); }); upd = go(360, "Update, keep files", [](Fl_Widget *, void *v) { ((Settings *)v)->install(true); }, 330); upd->hide();
		} else {
			struct utsname u; uname(&u); string cpu = "?", mem; double tot = 0, av = 0;
			for (auto &l : split(slurp("/proc/cpuinfo"), '\n')) if (!l.compare(0, 10, "model name")) cpu = l.substr(l.find(':') + 2);
			for (auto &l : split(slurp("/proc/meminfo"), '\n')) { if (!l.compare(0, 9, "MemTotal:")) tot = atof(l.c_str() + 9); if (!l.compare(0, 13, "MemAvailable:")) av = atof(l.c_str() + 13); }
			char b[600]; snprintf(b, sizeof b, "Cherrystone Tiny %s\n\nProcessor: %s\nMemory: %.0f MB, %.0f MB free\nLinux %s\n\nThe web browser is Dillo. It has no JavaScript, so sites like YouTube and Gmail don't work in it.\n\nThis isn't tested on many real computers yet.",
				slurp("/etc/tiny-version").c_str(), cpu.c_str(), tot / 1024, av / 1024, u.release);
			text(170, 62, 420, 300, b, 15);
		}
	}
	struct Swatch : Flat { const char *key; unsigned c; Swatch(int x, int y, const char *k, unsigned c) : Flat(x, y, 52, 30, "", RGB(c), c == 0xd9dce0 ? INK : FL_WHITE), key(k), c(c) {} };
	void swatches(int y, const char *key, std::initializer_list<unsigned> l) {
		int x = 170; for (unsigned c : l) { Swatch *b = new Swatch(x, y, key, c); x += 58;
			b->callback([](Fl_Widget *w, void *) { Swatch *s = (Swatch *)w; cfg_set(s->key, hex6(s->c)); run({"tiny", "jwmrc", "now"}); if (!strcmp(s->key, "accent")) { run({"tiny", "settings", "looks"}); s->window()->hide(); } }); } }
	void find_pics(const string &d, int deep) {
		DIR *h = opendir(d.c_str()); if (!h) return; vector<string> s;
		while (dirent *e = readdir(h)) if (e->d_name[0] != '.') { string p = d + "/" + e->d_name, x = fl_filename_ext(e->d_name); for (auto &c : x) c = tolower(c);
			if (is_dir(p)) s.push_back(p); else if ((x == ".jpg" || x == ".jpeg" || x == ".png" || x == ".gif") && pic.size() < 200) { pic.push_back(p); pics->add(p.substr(strlen(HOME) + 1).c_str()); } }
		closedir(h); if (deep) for (auto &p : s) find_pics(p, deep - 1);
	}
	void which() { int n = disk->value(); n > 0 && n <= (int)ours.size() && ours[n - 1] ? upd->show() : upd->hide(); pages[5]->redraw(); }
	void install(bool keep) {
		int n = disk->value(); if (n < 1 || n > (int)dk.size()) { fl_message("Pick a disk first."); return; } string name = disk->text(n);
		if (keep) { if (fl_choice("Update Cherrystone on this disk?\n%s\n\nYour files on it stay.", "Cancel", "Update", 0, name.c_str()) != 1) return; }
		else { const char *a = fl_input("This erases EVERYTHING on this disk:\n%s\n\nWindows, programs, photos, all of it. It can't be undone.\nCopy anything you want to keep with Rescue first.\n\nType ERASE to go on:", "", name.c_str()); if (!a) return; if (strcmp(a, "ERASE")) { fl_message("OK, nothing was changed."); return; } }
		inst->copy_label("Starting..."); ask_root((keep ? "update " : "install ") + dk[n - 1]);
	}
	void join() {
		int i = wifi->value(); if (i < 1 || i > (int)ssid.size()) return; string pw;
		if (locked[i - 1]) { const char *k = fl_password("Password for %s:", "", ssid[i - 1].c_str()); if (!k) return; pw = k; if (pw.size() < 8 || pw.size() > 63) { fl_alert("Wi-Fi passwords are 8 to 63 letters long."); return; } }
		ask_root("wifi " + hex(ssid[i - 1]) + " " + (pw.empty() ? "-" : hex(pw)));
	}
	static void tick(void *v) {
		Settings *s = (Settings *)v; string n = slurp("/run/net"), w = slurp("/run/wifi"), d = slurp("/run/drives");
		s->net->copy_label(n.empty() ? "Not connected" : n.c_str()); s->pages[0]->redraw();
		if (n + w + d + "x" != s->seen) {
			s->seen = n + w + d + "x"; s->wifi->clear(); s->ssid.clear(); s->locked.clear(); s->keep->clear(); s->kd.clear();
			for (auto &l : split(w, '\n')) { auto f = split(l, '\t'); if (f.size() < 3) continue; s->ssid.push_back(f[2]); s->locked.push_back(f[1].find("WPA") != string::npos || f[1].find("WEP") != string::npos);
				int q = atoi(f[0].c_str()); s->wifi->add((f[2] + (s->locked.back() ? "  (password)" : "  (open)") + (q > -60 ? "  strong" : q > -75 ? "  ok" : "  weak")).c_str()); }
			if (s->ssid.empty()) s->wifi->add(w.compare(0, 4, "none") ? "Looking..." : "No Wi-Fi in this computer, or not one I have a driver for");
			for (auto &x : drives()) if (x.usb) { s->kd.push_back(x); s->keep->add(drive_name(x).c_str()); }
			if (s->kd.empty()) s->keep->add("Plug in a USB drive");
		}
		string k = slurp("/run/disks"), at = slurp("/run/install"); if (at.size()) s->inst->copy_label(at.c_str());
		if (k != s->seen2) {
			s->seen2 = k; s->disk->clear(); s->dk.clear(); s->ours.clear();
			for (auto &l : split(k, '\n')) { auto f = split(l, '\t'); if (f.size() < 5) continue; s->dk.push_back(f[0]); s->ours.push_back(f[3] == "ours");
				s->disk->add((f[4] + ", " + nice_size(atof(f[1].c_str())) + (f[2] == "usb" ? ", USB drive" : "") + (f[3] == "ours" ? ", has Cherrystone on it" : f[3] == "empty" ? ", empty" : f[3] == "windows" ? ", has Windows files on it" : ", has something on it")).c_str()); }
			if (s->dk.empty()) s->disk->add("No hard disk I can use"); s->which();
		}
		Fl::repeat_timeout(2, tick, v);
	}
};

// ---------- turn off ----------
struct Off : Fl_Double_Window {
	Off() : Fl_Double_Window(360, 150, "Turn off") {
		Fl_Box *b = new Fl_Box(20, 14, 320, 50, "Save your notes first."); b->align(FL_ALIGN_LEFT | FL_ALIGN_INSIDE); b->labelfont(THIN); b->labelsize(26);
		Flat *f = new Flat(20, 84, 156, 46, "Turn off", ACCENT, FL_WHITE); f->labelsize(16); f->callback([](Fl_Widget *w, void *) { ask_root("off"); w->window()->hide(); });
		f = new Flat(184, 84, 156, 46, "Restart"); f->labelsize(16); f->callback([](Fl_Widget *w, void *) { ask_root("restart"); w->window()->hide(); });
		end();
	}
};

// ---------- after the screen size changes: exits with 0 only if somebody says it looks right ----------
struct Confirm : Fl_Double_Window {
	Confirm() : Fl_Double_Window(400, 150, "Screen") {
		Fl_Box *b = new Fl_Box(20, 14, 360, 50, "Does this look right?"); b->align(FL_ALIGN_LEFT | FL_ALIGN_INSIDE); b->labelfont(THIN); b->labelsize(26);
		Flat *f = new Flat(20, 84, 176, 46, "Keep it", ACCENT, FL_WHITE); f->callback([](Fl_Widget *, void *) { exit(0); });
		f = new Flat(204, 84, 176, 46, "Go back"); f->callback([](Fl_Widget *, void *) { exit(1); });
		end(); callback([](Fl_Widget *, void *) { exit(1); }); Fl::add_timeout(15, [](void *) { exit(1); });
	}
};

int main(int c, char **v) {
	string what = c > 1 ? v[1] : "home", arg = c > 2 ? v[2] : ""; char *no[] = {v[0], 0};
	if (what == "unmute") return unmute(c > 2 ? atoi(v[2]) : 80);
	if (what == "play-wav") return play_wav(v[2]); if (what == "play-cd" && c > 3) return play_cd(v[2], atoi(v[3]));
	load_colors(); if (what == "jwmrc") return jwmrc(arg == "now"); srand(time(0) ^ getpid());
	signal(SIGPIPE, SIG_IGN); for (int f = open("/dev/null", O_RDWR); f >= 0 && f < 3;) f = open("/dev/null", O_RDWR); if (chdir(HOME)) {}
	Fl::event_dispatch(watch_keys); if (what != "home") Fl_Window::default_xclass("tiny"); looks(); fl_open_display(); Fl::get_system_colors(); looks();
	if (what == "shoot") { boxes(); return shoot(); }
	Fl_Window *w = what == "files" ? (Fl_Window *)new Files(arg.empty() ? HOME : arg) : what == "notes" ? (Fl_Window *)new Notes(arg)
		: what == "settings" ? (Fl_Window *)new Settings(arg) : what == "off" ? (Fl_Window *)new Off : what == "confirm" ? (Fl_Window *)new Confirm
		: what == "music" ? (Fl_Window *)new Music(arg) : what == "rescue" ? (Fl_Window *)new Rescue : what == "apps" ? (Fl_Window *)new Apps : what == "pictures" ? (Fl_Window *)new Pictures(arg) : what == "paint" ? (Fl_Window *)new Paint(arg) : what == "calc" ? (Fl_Window *)new Calc
		: what == "sheet" ? (Fl_Window *)new Sheet(arg) : what == "chat" ? (Fl_Window *)new Chat : what == "ssh" ? (Fl_Window *)new Remote : what == "tasks" ? (Fl_Window *)new Tasks : what == "shot" ? (Fl_Window *)new Shot : what == "games" ? (Fl_Window *)new Games : what == "solitaire" ? (Fl_Window *)new Solitaire
		: what == "mines" ? (Fl_Window *)new Mines(cfg("mines") == "big") : what == "snake" ? (Fl_Window *)new Snake : what == "blocks" ? (Fl_Window *)new Blocks : (Fl_Window *)new Home;
	if (what != "home") { w->xclass("tiny"); place(w); }
	w->show(1, no); boxes(); w->redraw(); return Fl::run();
}
