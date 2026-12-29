// The games: solitaire, minesweeper, snake and blocks. Everything is drawn here, there are no picture files.
static int best(const string &g, int now) { int b = atoi(cfg("best." + g).c_str()); if (now > b) { cfg_set("best." + g, std::to_string(now)); return now; } return b; }
struct Game : Fl_Double_Window {
	Fl_Box *info; int top = 36;
	Game(int w, int h, const char *t) : Fl_Double_Window(w, h, t) {
		color(DARK);
		Fl_Box *bar = new Fl_Box(FL_FLAT_BOX, 0, 0, w, 36, ""); bar->color(LIGHT);
		info = new Fl_Box(210, 0, w - 220, 36); info->align(FL_ALIGN_RIGHT | FL_ALIGN_INSIDE); info->labelsize(15); info->labelfont(SEMI);
	}
	Flat *bar_button(int x, int w, const char *l, void (*f)(Game *)) {
		Flat *b = new Flat(x, 0, w, 36, l); b->clear_visible_focus();
		b->callback([](Fl_Widget *w, void *p) { ((void (*)(Game *))p)((Game *)w->window()); }, (void *)f); return b; }
	void say(const string &s) { info->copy_label(s.c_str()); redraw(); }
	virtual void fresh() = 0;
};

// ---------- solitaire ----------
struct Solitaire : Game {
	// piles: 0 = face down stack, 1 = turned over, 2-5 = the four finished piles, 6-12 = the columns
	struct Card { int suit, rank; bool up; };
	typedef vector<vector<Card>> Table;
	Table t; vector<Table> before; int from = -1, idx = 0, mx = 0, my = 0, px = 0, py = 0, moves = 0; bool drag = false, won = false;
	enum { CW = 66, CH = 90, GAP = 14 };
	Solitaire() : Game(7 * CW + 8 * GAP, std::min(480, screen_h() - 36), "Solitaire") {
		bar_button(0, 100, "New game", [](Game *g) { g->fresh(); });
		bar_button(100, 80, "Undo", [](Game *g) { Solitaire *s = (Solitaire *)g; if (s->before.empty() || s->won) return; s->t = s->before.back(); s->before.pop_back(); s->moves++; s->show_info(); });
		end(); fresh();
	}
	void show_info() { say(won ? "You won!" : std::to_string(moves) + (moves == 1 ? " move" : " moves")); }
	void fresh() {
		vector<Card> d; for (int i = 0; i < 52; i++) d.push_back({i / 13, i % 13, false});
		for (int i = 51; i > 0; i--) std::swap(d[i], d[rand() % (i + 1)]);
		t.assign(13, {}); before.clear(); moves = 0; won = false; from = -1;
		for (int c = 0; c < 7; c++) for (int n = 0; n <= c; n++) { t[6 + c].push_back(d.back()); d.pop_back(); t[6 + c].back().up = n == c; }
		t[0] = d; show_info();
	}
	int pile_x(int p) { return GAP + (p < 2 ? p : p < 6 ? p + 1 : p - 6) * (CW + GAP); }
	int pile_y(int p) { return p < 6 ? top + 12 : top + 12 + CH + 16; }
	int card_y(int p, int i) {
		int y = pile_y(p); if (p < 6) return y;
		int up = 0, dn = 0; for (auto &c : t[p]) c.up ? up++ : dn++;
		int step = up > 1 ? std::min(24, (h() - y - CH - 8 - dn * 9) / (up - 1)) : 24; // squeeze long columns
		for (int k = 0; k < i; k++) y += t[p][k].up ? step : 9;
		return y;
	}
	void card(int x, int y, const Card &c) {
		if (!c.up) { fl_rectf(x, y, CW, CH, ACCENT); fl_color(FL_WHITE); fl_rect(x, y, CW, CH); return; }
		static const char *suit[] = {"\u2660", "\u2665", "\u2663", "\u2666"}, *rank[] = {"A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"};
		fl_rectf(x, y, CW, CH, FL_WHITE); fl_color(RGB(0xaab0b5)); fl_rect(x, y, CW, CH);
		fl_color(c.suit & 1 ? RGB(0xd81e3c) : INK); fl_font(SEMI, 18); fl_draw(rank[c.rank], x + 6, y + 18);
		fl_font(SYMBOLS, 16); fl_draw(suit[c.suit], x + CW - 20, y + 18);
		fl_font(SYMBOLS, 38); fl_draw(suit[c.suit], x, y + 26, CW, CH - 28, FL_ALIGN_CENTER);
	}
	void draw() {
		Fl_Double_Window::draw(); fl_rectf(0, top, w(), h() - top, RGB(0x1c5c36));
		for (int p = 0; p < 13; p++) {
			int x = pile_x(p), y = pile_y(p); fl_color(RGB(0x4c8a62)); fl_rect(x, y, CW, CH);
			if (p == 0 && t[0].empty() && !t[1].empty()) { fl_font(FL_HELVETICA, 13); fl_color(FL_WHITE); fl_draw("Again", x, y, CW, CH, FL_ALIGN_CENTER); }
			int n = t[p].size(); if (drag && p == from) n = idx;
			if (p < 6) { if (n) card(x, y, t[p][n - 1]); } else for (int i = 0; i < n; i++) card(x, card_y(p, i), t[p][i]);
		}
		if (drag) for (size_t i = idx; i < t[from].size(); i++) card(mx - px, my - py + (int)(i - idx) * 24, t[from][i]);
	}
	bool fits(int f, int i, int p) { // can card i of pile f, and everything on it, go on pile p?
		const Card &c = t[f][i]; bool last = i == (int)t[f].size() - 1;
		if (p == f || p < 2) return false;
		if (p < 6) return last && (t[p].empty() ? c.rank == 0 : t[p].back().suit == c.suit && t[p].back().rank == c.rank - 1);
		return t[p].empty() ? c.rank == 12 : t[p].back().up && (t[p].back().suit ^ c.suit) & 1 && t[p].back().rank == c.rank + 1;
	}
	void remember() { before.push_back(t); if (before.size() > 200) before.erase(before.begin()); moves++; }
	void go(int f, int i, int p) {
		remember(); t[p].insert(t[p].end(), t[f].begin() + i, t[f].end()); t[f].resize(i, Card{0, 0, false});
		if (f > 5 && i) t[f].back().up = true;
		won = t[2].size() + t[3].size() + t[4].size() + t[5].size() == 52; show_info();
	}
	bool find(int x, int y) {
		for (int p = 0; p < 13; p++) {
			int X = pile_x(p); if (x < X || x >= X + CW) continue;
			if (p < 6) { if (y >= pile_y(p) && y < pile_y(p) + CH) { from = p; idx = std::max(0, (int)t[p].size() - 1); return true; } continue; }
			for (int i = t[p].size() - 1; i >= 0; i--) if (y >= card_y(p, i) && y < card_y(p, i) + CH) { from = p; idx = i; return true; }
		}
		return false;
	}
	int handle(int e) {
		int x = Fl::event_x(), y = Fl::event_y();
		if (e == FL_PUSH && y > top) {
			from = -1; drag = false; if (won || !find(x, y)) return 1;
			if (from == 0) { // turn one over, or start again
				if (t[0].empty() && t[1].empty()) return 1;
				remember(); if (t[0].empty()) { while (!t[1].empty()) { t[0].push_back(t[1].back()); t[0].back().up = false; t[1].pop_back(); } }
				else { t[1].push_back(t[0].back()); t[1].back().up = true; t[0].pop_back(); }
				from = -1; show_info(); return 1;
			}
			if (t[from].empty() || !t[from][idx].up) { from = -1; return 1; }
			if (Fl::event_clicks()) { Fl::event_clicks(0); for (int p = 2; p < 6; p++) if (from > 0 && (from < 2 || from > 5) && fits(from, idx, p)) { go(from, idx, p); break; } from = -1; return 1; }
			px = x - pile_x(from); py = y - card_y(from, idx); mx = x; my = y; return 1;
		}
		if (e == FL_DRAG && from > 0) { if (drag || abs(x - mx) + abs(y - my) > 4) { drag = true; mx = x; my = y; redraw(); } return 1; }
		if (e == FL_RELEASE && from > 0) {
			if (drag) { // it goes to the pile its middle is over
				int cx = mx - px + CW / 2, cy = my - py + CH / 2, f = from; drag = false;
				for (int p = 2; p < 13; p++) if (cx >= pile_x(p) - GAP / 2 && cx < pile_x(p) + CW + GAP / 2 && (p < 6 ? cy < pile_y(6) : cy >= pile_y(6) - 8) && fits(f, idx, p)) { go(f, idx, p); break; }
				redraw();
			}
			from = -1; return 1;
		}
		return Fl_Double_Window::handle(e);
	}
};

// ---------- minesweeper ----------
struct Mines : Game {
	int S = side(), N, M, left, state; vector<char> mine, open, flag; bool laid;
	static int side() { return screen_h() < 520 ? 24 : 26; }
	Mines(bool big) : Game((big ? 20 : 12) * side(), 36 + (big ? 15 : 12) * side(), "Minesweeper"), N(big ? 20 : 12), M(big ? 15 : 12) {
		bar_button(0, 76, "New", [](Game *g) { g->fresh(); });
		bar_button(76, 90, big ? "Smaller" : "Bigger", [](Game *g) { cfg_set("mines", ((Mines *)g)->N == 20 ? "small" : "big"); run({"tiny", "mines"}); g->hide(); });
		info->resize(166, 0, w() - 176, 36); end(); fresh();
	}
	int count() { return N == 20 ? 50 : 20; }
	void fresh() { mine.assign(N * M, 0); open = flag = mine; laid = false; state = 0; left = N * M - count(); show_info(); }
	void show_info() { int f = 0; for (char c : flag) f += c; say(state == 1 ? "You won!" : state == 2 ? "Boom" : std::to_string(count() - f) + " mines"); }
	template <class F> void around(int i, F f) { for (int y = -1; y < 2; y++) for (int x = -1; x < 2; x++) { int X = i % N + x, Y = i / N + y; if ((x || y) && X >= 0 && Y >= 0 && X < N && Y < M) f(Y * N + X); } }
	int near(int i) { int n = 0; around(i, [&](int j) { n += mine[j]; }); return n; }
	void dig(int i) {
		if (flag[i]) return;
		if (!laid) { // the first one is always safe, with room around it
			vector<char> no(N * M, 0); no[i] = 1; around(i, [&](int j) { no[j] = 1; }); laid = true;
			for (int n = count(); n;) { int j = rand() % (N * M); if (!no[j] && !mine[j]) { mine[j] = 1; n--; } }
		}
		if (mine[i]) { state = 2; return; }
		vector<int> q{i};
		while (!q.empty()) { int j = q.back(); q.pop_back(); if (open[j] || flag[j]) continue; open[j] = 1; left--; if (!near(j)) around(j, [&](int k) { if (!open[k]) q.push_back(k); }); }
		if (!left) state = 1;
	}
	void draw() {
		Fl_Double_Window::draw(); static const Fl_Color c[] = {INK, BLUE, GREEN, RGB(0xd81e3c), PURPLE, RGB(0x9a4a10), TEAL, INK, DIM};
		for (int i = 0; i < N * M; i++) {
			int x = i % N * S, y = top + i / N * S; bool m = state == 2 && mine[i];
			fl_rectf(x, y, S, S, FL_WHITE); fl_rectf(x, y, S - 1, S - 1, m ? RGB(0xd81e3c) : open[i] ? LIGHT : RGB(0xb4bbc1));
			if (m) { fl_color(FL_WHITE); fl_font(SYMBOLS, 16); fl_draw("\u25cf", x, y, S, S, FL_ALIGN_CENTER); }
			else if (flag[i]) { fl_color(RGB(0xd81e3c)); fl_font(SYMBOLS, 16); fl_draw("\u2691", x, y, S, S, FL_ALIGN_CENTER); }
			else if (open[i]) if (int n = near(i)) { char b[2] = {(char)('0' + n), 0}; fl_color(c[n]); fl_font(SEMI, 16); fl_draw(b, x, y, S, S, FL_ALIGN_CENTER); }
		}
	}
	int handle(int e) {
		if (e == FL_PUSH && Fl::event_y() > top) {
			int x = Fl::event_x() / S, y = (Fl::event_y() - top) / S; if (state || x >= N || y >= M) return 1; int i = y * N + x;
			if (Fl::event_button() == FL_RIGHT_MOUSE) { if (!open[i]) flag[i] ^= 1; } else if (!open[i]) dig(i);
			show_info(); return 1;
		}
		return Fl_Double_Window::handle(e);
	}
};

// ---------- snake ----------
struct Snake : Game {
	enum { S = 20, N = 24, M = 18 }; vector<int> s; int food, dir, score; vector<int> turns; bool going, dead;
	Snake() : Game(N * S, 36 + M * S, "Snake") {
		bar_button(0, 100, "New game", [](Game *g) { g->fresh(); }); end(); fresh(); Fl::add_timeout(.15, step, this);
	}
	void place_food() { do food = rand() % (N * M); while (std::find(s.begin(), s.end(), food) != s.end()); }
	void fresh() { s = {9 * N + 8, 9 * N + 7, 9 * N + 6}; dir = 1; turns.clear(); score = 0; going = dead = false; place_food(); say("Press an arrow key"); }
	static void step(void *v) {
		Snake *g = (Snake *)v; Fl::repeat_timeout(std::max(.06, .15 - g->score * .002), step, v);
		if (!g->going || g->dead) return;
		if (!g->turns.empty()) { g->dir = g->turns[0]; g->turns.erase(g->turns.begin()); }
		int h = g->s[0], x = h % N, y = h / N; if (g->dir == 1) x++; else if (g->dir == -1) x--; else if (g->dir == N) y++; else y--;
		int n = y * N + x; bool eat = n == g->food;
		if (x < 0 || y < 0 || x >= N || y >= M || std::find(g->s.begin(), g->s.end() - (eat ? 0 : 1), n) != g->s.end() - (eat ? 0 : 1)) {
			g->dead = true; g->say(std::to_string(g->score) + " points, best is " + std::to_string(best("snake", g->score))); return; }
		g->s.insert(g->s.begin(), n); if (eat) { g->score++; if ((int)g->s.size() < N * M) g->place_food(); } else g->s.pop_back();
		g->say(std::to_string(g->score)); 
	}
	void draw() {
		Fl_Double_Window::draw(); fl_rectf(0, top, w(), h() - top, DARK);
		fl_rectf(food % N * S + 3, top + food / N * S + 3, S - 6, S - 6, RGB(0xf0b429));
		for (size_t i = 0; i < s.size(); i++) fl_rectf(s[i] % N * S + 1, top + s[i] / N * S + 1, S - 2, S - 2, dead ? DIM : i ? GREEN : RGB(0x6fd08c));
	}
	int handle(int e) {
		if (e == FL_FOCUS) return 1;
		if (e == FL_KEYBOARD || e == FL_SHORTCUT) {
			int k = Fl::event_key(), d = k == FL_Right ? 1 : k == FL_Left ? -1 : k == FL_Down ? N : k == FL_Up ? -N : 0;
			if (d) { int now = turns.empty() ? dir : turns.back(); if (d != -now && d != now && turns.size() < 2) turns.push_back(d); if (d != -now) going = true; return 1; }
			if (dead && (k == FL_Enter || k == ' ')) { fresh(); return 1; }
		}
		return Fl_Double_Window::handle(e);
	}
};

// ---------- blocks ----------
struct Blocks : Game {
	enum { N = 10, M = 20 }; const int S = side(); int g[M][N], kind, next, rot, x, y, score, lines; bool over, pause;
	static int side() { return screen_h() < 520 ? 18 : 20; }
	Blocks() : Game(N * side() + 130, 36 + M * side(), "Blocks") {
		bar_button(0, 100, "New game", [](Game *g) { g->fresh(); }); bar_button(100, 80, "Pause", [](Game *g) { Blocks *b = (Blocks *)g; b->pause = !b->pause; b->redraw(); });
		end(); fresh(); Fl::add_timeout(.5, fall, this);
	}
	static bool cell(int k, int r, int cx, int cy) { // is this square of the 4x4 (or 3x3) piece filled in?
		static const char *p[] = {"....####........", "##..##..........", ".#.###...", ".####....", "##..##...", "#..###...", "..####..."};
		int n = k == 0 ? 4 : k == 1 ? 2 : 3; if (cx < 0 || cy < 0 || cx >= n || cy >= n) return false;
		for (int i = 0; i < (r & 3); i++) { int t = cx; cx = cy; cy = n - 1 - t; }
		return p[k][k == 1 ? cy * 4 + cx : cy * n + cx] == '#';
	}
	static Fl_Color tint(int k) { static const Fl_Color c[] = {TEAL, RGB(0xe0a01c), PURPLE, GREEN, RGB(0xd81e3c), BLUE, RGB(0xe0701c)}; return c[k]; }
	bool ok(int r, int X, int Y) { for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) if (cell(kind, r, i, j)) { int a = X + i, b = Y + j; if (a < 0 || a >= N || b >= M || (b >= 0 && g[b][a])) return false; } return true; }
	void spawn() { kind = next; next = rand() % 7; rot = 0; x = kind == 1 ? 4 : 3; y = 0; if (!ok(rot, x, y)) { over = true; say("Best " + std::to_string(best("blocks", score))); } }
	void fresh() { memset(g, 0, sizeof g); score = lines = 0; over = pause = false; next = rand() % 7; spawn(); say(""); }
	void land() {
		for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) if (cell(kind, rot, i, j) && y + j >= 0) g[y + j][x + i] = kind + 1;
		int n = 0; for (int r = M - 1; r >= 0; r--) { bool full = true; for (int c = 0; c < N; c++) full &= g[r][c] != 0;
			if (full) { n++; for (int q = r; q > 0; q--) memcpy(g[q], g[q - 1], sizeof g[0]); memset(g[0], 0, sizeof g[0]); r++; } }
		static const int pts[] = {0, 100, 300, 500, 800}; score += pts[n] * (lines / 10 + 1); lines += n; spawn();
	}
	static void fall(void *v) {
		Blocks *b = (Blocks *)v; Fl::repeat_timeout(std::max(.08, .6 - b->lines / 10 * .06), fall, v);
		if (b->over || b->pause) return; if (b->ok(b->rot, b->x, b->y + 1)) b->y++; else b->land(); b->redraw();
	}
	void draw() {
		Fl_Double_Window::draw(); fl_rectf(0, top, w(), h() - top, RGB(0x2a2b30)); fl_rectf(0, top, N * S, M * S, RGB(0x16171a));
		auto sq = [&](int X, int Y, Fl_Color c) { fl_rectf(X + 1, Y + 1, S - 2, S - 2, c); };
		if (!pause) {
			for (int r = 0; r < M; r++) for (int c = 0; c < N; c++) if (g[r][c]) sq(c * S, top + r * S, over ? DIM : tint(g[r][c] - 1));
			if (!over) for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) if (cell(kind, rot, i, j) && y + j >= 0) sq((x + i) * S, top + (y + j) * S, tint(kind));
		}
		int X = N * S + 20; for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) if (cell(next, 0, i, j)) sq(X + i * S, top + 44 + j * S, tint(next));
		fl_color(FL_WHITE); fl_font(FL_HELVETICA, 14); fl_draw("Next", X, top + 30);
		fl_draw("Score", X, top + 160); fl_draw("Lines", X, top + 220); fl_font(THIN, 26); fl_draw(std::to_string(score).c_str(), X, top + 188); fl_draw(std::to_string(lines).c_str(), X, top + 248);
		if (over || pause) { fl_font(THIN, 28); fl_draw(over ? "Game over" : "Paused", 0, top, N * S, M * S, FL_ALIGN_CENTER); }
	}
	int handle(int e) {
		if (e == FL_FOCUS) return 1;
		if (e == FL_KEYBOARD || e == FL_SHORTCUT) {
			int k = Fl::event_key(); if (k == 'p' && !over) { pause = !pause; redraw(); return 1; }
			if (over) { if (k == FL_Enter) { fresh(); return 1; } return Fl_Double_Window::handle(e); }
			if (!pause) {
				if (k == FL_Left) { if (ok(rot, x - 1, y)) x--; } else if (k == FL_Right) { if (ok(rot, x + 1, y)) x++; }
				else if (k == FL_Down) { if (ok(rot, x, y + 1)) y++; } else if (k == ' ') { while (ok(rot, x, y + 1)) y++; land(); }
				else if (k == FL_Up) { for (int d : {0, -1, 1, -2, 2}) if (ok(rot + 1, x + d, y)) { rot = (rot + 1) & 3; x += d; break; } }
				else return Fl_Double_Window::handle(e);
				redraw(); return 1;
			}
		}
		return Fl_Double_Window::handle(e);
	}
};

struct Games : Fl_Double_Window {
	Games() : Fl_Double_Window(416, 296, "Games") {
		color(DARK); static const char *n[] = {"Solitaire", "Minesweeper", "Snake", "Blocks"}, *c[] = {"solitaire", "mines", "snake", "blocks"}; Fl_Color k[] = {GREEN, BLUE, TEAL, PURPLE};
		for (int i = 0; i < 4; i++) { Tile *t = new Tile(n[i], k[i], {"tiny", c[i]}); t->resize(8 + i % 2 * 204, 8 + i / 2 * 144, 196, 136); }
		end();
	}
};
