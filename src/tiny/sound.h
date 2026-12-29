// Sound: the music window, and the small players it starts.
// MP3s go to mpg123. WAV files and CDs are read here and written straight to /dev/dsp.
#include <fcntl.h>
#include <sys/ioctl.h>
#include <linux/soundcard.h>
#include <linux/cdrom.h>
#include <sound/asound.h>

// Most cards start silent. This turns on everything that leads to the speakers.
static int unmute(int pct) {
	for (int card = 0; card < 4; card++) {
		char p[40]; sprintf(p, "/dev/snd/controlC%d", card); int fd = open(p, O_RDWR); if (fd < 0) continue;
		struct snd_ctl_elem_list l; memset(&l, 0, sizeof l); if (ioctl(fd, SNDRV_CTL_IOCTL_ELEM_LIST, &l) || !l.count) { close(fd); continue; }
		vector<struct snd_ctl_elem_id> id(l.count); l.space = l.count; l.pids = id.data(); if (ioctl(fd, SNDRV_CTL_IOCTL_ELEM_LIST, &l)) { close(fd); continue; }
		for (unsigned i = 0; i < l.used; i++) {
			string n = (char *)id[i].name; bool vol = n.find("Playback Volume") != string::npos, sw = n.find("Playback Switch") != string::npos, yes = false;
			for (const char *w : {"Master", "PCM", "Speaker", "Headphone", "Front", "Wave", "DAC", "Line Out"}) yes |= n.compare(0, strlen(w), w) == 0;
			if (!yes || (!vol && !sw)) continue;
			struct snd_ctl_elem_info in; memset(&in, 0, sizeof in); in.id = id[i]; if (ioctl(fd, SNDRV_CTL_IOCTL_ELEM_INFO, &in) || !(in.access & SNDRV_CTL_ELEM_ACCESS_WRITE)) continue;
			struct snd_ctl_elem_value v; memset(&v, 0, sizeof v); v.id = id[i];
			for (unsigned c = 0; c < in.count && c < 128; c++)
				v.value.integer.value[c] = in.type == SNDRV_CTL_ELEM_TYPE_BOOLEAN ? 1 : in.value.integer.min + (in.value.integer.max - in.value.integer.min) * pct / 100;
			if (in.type == SNDRV_CTL_ELEM_TYPE_BOOLEAN || in.type == SNDRV_CTL_ELEM_TYPE_INTEGER) ioctl(fd, SNDRV_CTL_IOCTL_ELEM_WRITE, &v);
		}
		close(fd);
	}
	return 0;
}
static int volume(int set = -1) { // reads it, or changes it
	int fd = open("/dev/mixer", O_RDWR), mask = 0, v = 0; if (fd < 0) return -1;
	ioctl(fd, SOUND_MIXER_READ_DEVMASK, &mask); int ch = mask & SOUND_MASK_VOLUME ? SOUND_MIXER_VOLUME : SOUND_MIXER_PCM;
	if (set >= 0) { v = set | set << 8; ioctl(fd, MIXER_WRITE(ch), &v); } else ioctl(fd, MIXER_READ(ch), &v);
	close(fd); return v & 255;
}
static int dsp(int rate, int ch, int bits) {
	int fd = open("/dev/dsp", O_WRONLY), f = bits == 8 ? AFMT_U8 : AFMT_S16_LE; if (fd < 0) return -1;
	int r = rate, c = ch; if (ioctl(fd, SNDCTL_DSP_SETFMT, &f) || ioctl(fd, SNDCTL_DSP_CHANNELS, &c) || c != ch || ioctl(fd, SNDCTL_DSP_SPEED, &r)) { close(fd); return -1; }
	return fd;
}
static bool put_all(int fd, const char *b, int n) { while (n > 0) { int k = write(fd, b, n); if (k <= 0) return false; b += k; n -= k; } return true; }
static int play_wav(const char *p) {
	FILE *f = fopen(p, "rb"); unsigned char h[12], k[8], m[16]; int fd = -1, size = 0; if (!f || fread(h, 1, 12, f) != 12 || memcmp(h, "RIFF", 4) || memcmp(h + 8, "WAVE", 4)) return 2;
	while (fread(k, 1, 8, f) == 8) {
		unsigned n = k[4] | k[5] << 8 | k[6] << 16 | (unsigned)k[7] << 24;
		if (!memcmp(k, "fmt ", 4) && n >= 16) {
			if (fread(m, 1, 16, f) != 16) return 2;
			int kind = m[0] | m[1] << 8, bits = m[14] | m[15] << 8; if ((kind != 1 && kind != 0xfffe) || (bits != 8 && bits != 16)) return 2;
			fd = dsp(m[4] | m[5] << 8 | m[6] << 16, m[2], bits); size = m[12]; if (fd < 0) return 3; n -= 16;
		} else if (!memcmp(k, "data", 4)) {
			if (fd < 0 || !size) return 2;
			char b[4096]; while (n) { int r = fread(b, 1, std::min(n, 4096u), f); if (r <= 0) break; n -= r; if (!put_all(fd, b, r / size * size)) return 3; }
			ioctl(fd, SNDCTL_DSP_SYNC, 0); return 0;
		}
		fseek(f, n + (n & 1), SEEK_CUR);
	}
	return 2;
}
// the music tracks on a CD: number, first and last+1 frame (75 of them in a second)
struct Track { int n, from, to; };
static vector<Track> cd_tracks(const string &dev) {
	vector<Track> v; int fd = open(dev.c_str(), O_RDONLY | O_NONBLOCK); struct cdrom_tochdr h; if (fd < 0) return v;
	if (ioctl(fd, CDROM_DRIVE_STATUS, CDSL_CURRENT) == CDS_DISC_OK && !ioctl(fd, CDROMREADTOCHDR, &h)) {
		int last = -1; bool audio = false;
		for (int i = h.cdth_trk0; i <= h.cdth_trk1 + 1; i++) {
			struct cdrom_tocentry e; memset(&e, 0, sizeof e); e.cdte_track = i > h.cdth_trk1 ? CDROM_LEADOUT : i; e.cdte_format = CDROM_LBA; if (ioctl(fd, CDROMREADTOCENTRY, &e)) break;
			if (last >= 0 && audio) v.push_back({i - 1, last, e.cdte_addr.lba});
			last = e.cdte_addr.lba; audio = !(e.cdte_ctrl & CDROM_DATA_TRACK);
		}
	}
	close(fd); return v;
}
static int play_cd(const char *dev, int n) {
	for (auto &t : cd_tracks(dev)) if (t.n == n) {
		int fd = open(dev, O_RDONLY | O_NONBLOCK), out = dsp(44100, 2, 16); if (fd < 0 || out < 0) return 3;
		static unsigned char b[CD_FRAMESIZE_RAW * 8]; int bad = 0;
		for (int at = t.from; at < t.to; at += 8) {
			struct cdrom_read_audio r; memset(&r, 0, sizeof r); r.addr.lba = at; r.addr_format = CDROM_LBA; r.nframes = std::min(8, t.to - at); r.buf = b;
			if (ioctl(fd, CDROMREADAUDIO, &r)) { if (++bad > 20) return 4; memset(b, 0, sizeof b); } else bad = 0; // scratches turn into short silences
			if (!put_all(out, (char *)b, r.nframes * CD_FRAMESIZE_RAW)) return 3;
		}
		ioctl(out, SNDCTL_DSP_SYNC, 0); return 0;
	}
	return 2;
}

struct Slide : Fl_Widget { // a flat volume bar
	int v = 0; Slide(int x, int y, int w, int h) : Fl_Widget(x, y, w, h) {}
	void draw() { fl_rectf(x(), y(), w(), h(), LIGHT); fl_rectf(x(), y() + h() / 2 - 3, w() - 14, 6, RGB(0xc5c8cc)); int f = 3 + (w() - 14) * v / 100; fl_rectf(x(), y() + h() / 2 - 3, f, 6, ACCENT); fl_rectf(x() + f - 3, y() + h() / 2 - 9, 6, 18, ACCENT); }
	int handle(int e) { if (e == FL_PUSH || e == FL_DRAG) { v = std::max(0, std::min(100, (Fl::event_x() - x() - 3) * 100 / (w() - 14))); do_callback(); redraw(); return 1; } return e == FL_RELEASE; }
};
struct Music : Fl_Double_Window {
	Fl_Browser *side, *list; Fl_Box *now, *time; Flat *pp; Slide *vol; vector<string> songs, dirs; vector<Drive> ds; string cd, seen = "?";
	pid_t kid = 0; int at = -1; bool paused = false, still = false; double secs = 0;
	Music(string f) : Fl_Double_Window(600, 400, "Music") {
		side = new Fl_Browser(0, 0, 150, 316); side->type(FL_HOLD_BROWSER); side->box(PAD); side->color(LIGHT); side->textsize(14); side->format_char(0);
		side->callback([](Fl_Widget *, void *v) { ((Music *)v)->load(); }, this);
		list = new Fl_Browser(150, 0, 450, 316); list->type(FL_HOLD_BROWSER); list->box(PAD); list->textsize(15); list->format_char(0); list->when(FL_WHEN_RELEASE | FL_WHEN_ENTER_KEY | FL_WHEN_NOT_CHANGED);
		list->callback([](Fl_Widget *, void *v) { if (Fl::event_clicks() || Fl::event_key() == FL_Enter) { Fl::event_clicks(0); ((Music *)v)->play(((Music *)v)->list->value() - 1); } }, this);
		Fl_Box *b = new Fl_Box(FL_FLAT_BOX, 0, 316, 600, 84, ""); b->color(LIGHT);
		now = new Fl_Box(14, 320, 500, 32); now->align(FL_ALIGN_LEFT | FL_ALIGN_INSIDE | FL_ALIGN_CLIP); now->labelsize(18); now->labelfont(THIN); now->box(FL_FLAT_BOX); now->color(LIGHT);
		time = new Fl_Box(520, 320, 66, 32); time->align(FL_ALIGN_RIGHT | FL_ALIGN_INSIDE); time->labelsize(14); time->box(FL_FLAT_BOX); time->color(LIGHT);
		auto k = [&](int x, int w, const char *l, void (*f)(Music *)) { Flat *k = new Flat(x, 356, w, 34, l, RGB(0xe3e6e8)); k->callback([](Fl_Widget *w, void *p) { ((void (*)(Music *))p)((Music *)w->window()); }, (void *)f); return k; };
		pp = k(14, 90, "Play", [](Music *m) { m->toggle(); }); pp->color(ACCENT); pp->labelcolor(FL_WHITE);
		k(112, 80, "Back", [](Music *m) { m->play(m->at - 1); }); k(200, 80, "Next", [](Music *m) { m->play(m->at + 1); }); k(288, 80, "Stop", [](Music *m) { m->stop(); });
		b = new Fl_Box(392, 356, 60, 34, "Volume"); b->labelsize(14); vol = new Slide(458, 356, 130, 34);
		vol->callback([](Fl_Widget *w, void *) { volume(((Slide *)w)->v); }); resizable(list); end();
		if (f.size()) { size_t i = f.rfind('/'); dirs = {f.substr(0, i)}; }
		ask_root("drives"); tick(this); side->value(1); load();
		if (f.size()) for (size_t i = 0; i < songs.size(); i++) if (songs[i] == f) play(i);
	}
	~Music() { stop(); }
	void hide() { stop(); Fl_Double_Window::hide(); }
	static bool song(const string &n) { string e = fl_filename_ext(n.c_str()); return !strcasecmp(e.c_str(), ".mp3") || !strcasecmp(e.c_str(), ".wav"); }
	static void look(const string &d, int deep, vector<string> &out) {
		vector<string> f, s; DIR *h = opendir(d.c_str()); if (!h) return;
		while (dirent *e = readdir(h)) if (e->d_name[0] != '.') { string p = d + "/" + e->d_name; if (song(p)) f.push_back(p); else if (deep && is_dir(p)) s.push_back(p); }
		closedir(h); std::sort(f.begin(), f.end()); std::sort(s.begin(), s.end());
		for (auto &p : f) if (out.size() < 1000) out.push_back(p);
		for (auto &p : s) if (out.size() < 1000) look(p, deep - 1, out);
	}
	void sources() { // my files, then drives, then the CD
		int v = side->value(); side->clear(); string first = dirs.empty() ? HOME : dirs[0]; dirs = {first}; side->add(first == HOME ? "My files" : base(first).c_str());
		if (first != HOME) { dirs.push_back(HOME); side->add("My files"); }
		for (auto &d : drives()) { dirs.push_back("dev:" + d.dev); side->add(drive_name(d).c_str()); }
		cd = ""; for (const char *d : {"/dev/sr0", "/dev/sr1"}) if (cd.empty() && cd_tracks(d).size()) cd = d;
		if (cd.size()) { dirs.push_back("cd"); side->add("Music CD"); }
		side->value(v);
	}
	void load() {
		int i = side->value(); if (i < 1 || i > (int)dirs.size()) return; string d = dirs[i - 1]; stop(); songs.clear(); list->clear(); at = -1;
		if (d == "cd") for (auto &t : cd_tracks(cd)) { char b[60]; int s = (t.to - t.from) / 75; sprintf(b, "Track %d   %d:%02d", t.n, s / 60, s % 60); songs.push_back("cd:" + std::to_string(t.n)); list->add(b); }
		else {
			if (!d.compare(0, 4, "dev:")) d = open_drive(d.substr(4));
			if (d.size()) look(d, 5, songs); for (auto &s : songs) list->add(base(s).c_str());
		}
		if (access("/dev/dsp", F_OK)) {
			say("No sound card found yet"); static bool asked = false; if (!asked) { asked = true; Fl::add_timeout(.3, [](void *v) { ((Music *)v)->old_card(); }, this); }
		} else say(songs.empty() ? "No MP3 or WAV files in here" : songs.size() == 1 ? "1 song" : std::to_string(songs.size()) + " songs");
	}
	void old_card() {
		if (fl_choice("I can't find a sound card.\n\nIf this is a 90s computer with a Sound Blaster or something like it,\nI can look for that. If it freezes, turn it off and on again.", "Don't look", "Look for it", 0) != 1) return;
		say("Looking..."); unlink("/run/sound"); ask_root("sound"); 
		for (int n = 0; n < 200 && access("/run/sound", F_OK); n++) { usleep(100000); Fl::check(); }
		usleep(500000); if (access("/dev/dsp", F_OK)) { say("No sound card found"); return; } load(); vol->v = std::max(0, volume()); vol->redraw();
	}
	void say(const string &s) { now->copy_label(s.c_str()); now->redraw(); }
	void stop() { if (kid > 0) { kill(-kid, SIGCONT); kill(-kid, SIGTERM); waitpid(kid, 0, 0); } kid = 0; paused = false; secs = 0; pp->label("Play"); time->copy_label(""); pp->redraw(); time->redraw(); }
	void play(int i) {
		stop(); if (i < 0 || i >= (int)songs.size()) return; at = i; list->value(i + 1); string s = songs[i]; vector<string> a;
		if (!s.compare(0, 3, "cd:")) a = {"tiny", "play-cd", cd, s.substr(3)}; else if (!strcasecmp(fl_filename_ext(s.c_str()), ".wav")) a = {"tiny", "play-wav", s};
		else { a = {"mpg123", "-q", "-o", "oss", "-b", "256"}; if (slurp("/proc/cpuinfo").find("cpu family\t: 4") != string::npos) { a.push_back("--2to1"); a.push_back("-m"); } a.push_back("--"); a.push_back(s); } // a 486 can't do full quality
		vector<char *> v; for (auto &x : a) v.push_back((char *)x.c_str()); v.push_back(0); kid = fork();
		if (!kid) { setsid(); execvp(v[0], v.data()); _exit(127); }
		pp->label("Pause"); say(s.compare(0, 3, "cd:") ? base(s) : "Track " + s.substr(3)); redraw();
	}
	void toggle() { if (!kid) { play(list->value() > 0 ? list->value() - 1 : 0); return; } paused = !paused; kill(-kid, paused ? SIGSTOP : SIGCONT); pp->label(paused ? "Play" : "Pause"); pp->redraw(); }
	static void tick(void *v) {
		Music *m = (Music *)v; static int n = 0; if (n++ % 10 == 0) { string s = slurp("/run/drives") + (cd_tracks("/dev/sr0").size() ? "cd" : ""); if (s != m->seen) { m->seen = s; m->sources(); } int l = volume(); if (l >= 0 && l != m->vol->v) { m->vol->v = l; m->vol->redraw(); } }
		if (m->kid > 0) {
			int st; if (waitpid(m->kid, &st, WNOHANG) == m->kid) {
				bool bad = !WIFEXITED(st) || WEXITSTATUS(st) || m->secs < .4; int i = m->at; m->kid = 0; m->stop();
				if (bad) m->say(access("/dev/dsp", W_OK) ? "No sound card" : "Can't play this one"); else if (i + 1 < (int)m->songs.size()) m->play(i + 1); else m->say("That was the last one");
			} else if (!m->paused) { m->secs += .5; char b[20]; sprintf(b, "%d:%02d", (int)m->secs / 60, (int)m->secs % 60); if (!m->time->label() || strcmp(b, m->time->label())) { m->time->copy_label(b); m->time->redraw(); } }
		}
		Fl::repeat_timeout(.5, tick, v);
	}
};
