// Copies somebody's files off the computer's own disk to a USB drive. The disk is only ever read.
struct Rescue : Fl_Double_Window {
	Fl_Browser *from, *to; Fl_Box *say; Fl_Widget *bar; Flat *go; vector<Drive> fd, td; string seen = "?"; bool busy = false, quit = false;
	double total = 0, done = 0, shown = 0; int files = 0, copied = 0; vector<string> bad;
	struct Bar : Fl_Widget { double f = 0; Bar(int x, int y, int w, int h) : Fl_Widget(x, y, w, h) {} void draw() { fl_rectf(x(), y(), w(), h(), LIGHT); fl_rectf(x(), y(), (int)(w() * f), h(), ACCENT); } };
	Fl_Box *text(int y, int h, const char *l, int size, Fl_Font f, Fl_Color c) { Fl_Box *b = new Fl_Box(20, y, 480, h, l); b->align(FL_ALIGN_LEFT | FL_ALIGN_TOP | FL_ALIGN_INSIDE | FL_ALIGN_WRAP); b->labelsize(size); b->labelfont(f); b->labelcolor(c); return b; }
	Fl_Browser *pick(int y) { Fl_Browser *b = new Fl_Browser(20, y, 480, 66); b->type(FL_HOLD_BROWSER); b->box(PAD); b->color(LIGHT); b->textsize(15); b->format_char(0); return b; }
	Rescue() : Fl_Double_Window(520, 408, "Rescue files") {
		text(10, 40, "Rescue files", 30, THIN, INK);
		text(54, 40, "Copies your files from this computer to a USB drive. Windows itself and installed programs are left out. Nothing on the computer changes.", 14, FL_HELVETICA, DIM);
		text(100, 20, "Copy from", 14, SEMI, INK); from = pick(122); text(196, 20, "Copy to", 14, SEMI, INK); to = pick(218);
		say = text(294, 44, "", 14, FL_HELVETICA, INK); bar = new Bar(20, 344, 480, 8);
		go = new Flat(20, 362, 150, 34, "Copy my files", ACCENT, FL_WHITE); go->callback([](Fl_Widget *, void *v) { Rescue *r = (Rescue *)v; if (r->busy) r->quit = true; else r->start(); }, this);
		end(); callback([](Fl_Widget *, void *v) { if (Fl::event() == FL_SHORTCUT) return; Rescue *r = (Rescue *)v; if (r->busy) r->quit = true; else r->hide(); }, this);
		ask_root("drives"); tick(this);
	}
	static void tick(void *v) {
		Rescue *r = (Rescue *)v; string d = slurp("/run/drives");
		if (!r->busy && d != r->seen) {
			r->seen = d; r->from->clear(); r->to->clear(); r->fd.clear(); r->td.clear();
			for (auto &x : drives()) { r->fd.push_back(x); r->from->add(drive_name(x).c_str()); if (x.usb) { r->td.push_back(x); r->to->add(drive_name(x).c_str()); } }
			if (r->fd.empty()) r->from->add("No disks I can read"); if (r->td.empty()) r->to->add("Plug in a USB drive");
			for (size_t i = 0; i < r->fd.size(); i++) if (!r->fd[i].usb) { r->from->value(i + 1); break; } if (r->td.size() == 1) r->to->value(1);
		}
		Fl::repeat_timeout(1.5, tick, v);
	}
	static bool in(const string &n, std::initializer_list<const char *> l) { for (auto x : l) if (!strcasecmp(n.c_str(), x)) return true; return false; }
	// what isn't worth taking along. rel is the path from the top of the disk
	static bool skip(const string &rel, const string &n) {
		if (rel.find('/') == string::npos && in(n, {"Program Files", "Program Files (x86)", "ProgramData", "Recycled", "RECYCLER", "$Recycle.Bin", "System Volume Information", "Recovery", "MSOCache",
			"pagefile.sys", "hiberfil.sys", "swapfile.sys", "win386.swp", "386spart.par", "lost+found", "proc", "sys", "dev", "PerfLogs", "$WinREAgent"})) return true;
		size_t i = rel.find('/'); // the Windows folder has some of your things in it too, more so in 95 and 98
		if (i != string::npos && rel.find('/', i + 1) == string::npos && in(rel.substr(0, i), {"Windows", "WINNT", "WIN95", "WIN98", "Windows.old"}) &&
			!in(n, {"Desktop", "Favorites", "Profiles", "Application Data", "Personal", "Users", "Documents and Settings"})) return true;
		return in(n, {"Temporary Internet Files", "Temp"});
	}
	void walk(const string &root, const string &rel, const string &out, bool copy) {
		string d = rel.empty() ? root : root + "/" + rel; DIR *h = opendir(d.c_str()); if (!h) { if (copy) bad.push_back(rel); return; }
		vector<string> names; while (dirent *e = readdir(h)) if (strcmp(e->d_name, ".") && strcmp(e->d_name, "..")) names.push_back(e->d_name); closedir(h);
		for (auto &n : names) {
			if (quit) return; string r = rel.empty() ? n : rel + "/" + n, p = root + "/" + r; struct stat s; if (skip(r, n)) continue;
			if (lstat(p.c_str(), &s)) { if (copy) bad.push_back(r); continue; } // links go nowhere on another drive, so they're left out
			if (S_ISDIR(s.st_mode)) walk(root, r, out, copy);
			else if (S_ISREG(s.st_mode)) { if (!copy) { total += s.st_size; if (++files % 200 == 0) { note("Counting... " + std::to_string(files) + " files"); } } else one(p, out, r, s); }
		}
	}
	void note(const string &t) { say->copy_label(t.c_str()); redraw(); Fl::check(); }
	static string safe(const string &r) { string o; for (char c : r) o += strchr("\\:*?\"<>|", c) || (unsigned char)c < 32 ? '_' : c; return o; } // names that USB drives don't allow
	static bool dirs(const string &p) { for (size_t i = p.find('/', 5); i != string::npos; i = p.find('/', i + 1)) if (mkdir(p.substr(0, i).c_str(), 0755) && errno != EEXIST) return false; return true; }
	void one(const string &p, const string &out, const string &r, const struct stat &s) {
		string t = out + "/" + safe(r); int a = open(p.c_str(), O_RDONLY), b = -1; static char buf[65536]; bool ok = a >= 0 && dirs(t); double before = done;
		if (ok) b = open(t.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0644); ok = b >= 0;
		while (ok && !quit) {
			int n = read(a, buf, sizeof buf); if (n <= 0) { ok = n == 0; break; } if (!put_all(b, buf, n)) ok = false; done += n;
			if (done - shown > total / 200 || done < shown) { shown = done; ((Bar *)bar)->f = total ? std::min(1., done / total) : 0; note("Copying " + nice_size(done) + " of " + nice_size(total)); }
		}
		if (a >= 0) close(a); if (b >= 0) { if (close(b)) ok = false; struct timespec ts[2] = {s.st_mtim, s.st_mtim}; utimensat(AT_FDCWD, t.c_str(), ts, 0); if (!ok || quit) unlink(t.c_str()); }
		done = before + s.st_size; if (quit) return; if (ok) copied++; else bad.push_back(r);
	}
	void start() {
		int f = from->value(), t = to->value(); if (f < 1 || f > (int)fd.size() || t < 1 || t > (int)td.size()) { fl_message("Pick a disk to copy from and a USB drive to copy to."); return; }
		if (fd[f - 1].dev == td[t - 1].dev) { fl_message("Those are the same drive."); return; }
		note("Opening the disks..."); string A = open_drive(fd[f - 1].dev), B = open_drive(td[t - 1].dev); if (A.empty() || B.empty()) { note(""); return; }
		if (access(B.c_str(), W_OK)) { note(""); fl_alert("I can't save anything on that USB drive."); return; }
		busy = true; quit = false; total = done = shown = files = copied = 0; bad.clear(); go->label("Stop"); from->deactivate(); to->deactivate(); note("Counting...");
		walk(A, "", "", false); struct statvfs v; double room = statvfs(B.c_str(), &v) ? 0 : (double)v.f_bavail * v.f_frsize;
		string end; char b[64]; time_t now = ::time(0); strftime(b, sizeof b, "Rescued files %Y-%m-%d %H%M%S", localtime(&now));
		if (quit) end = "Stopped. Nothing was copied.";
		else if (!files) end = "There aren't any files on that disk, other than Windows and programs.";
		else if (total + files * 4096. > room) end = "There's " + nice_size(total) + " of files, but only " + nice_size(room) + " free on the USB drive. Nothing was copied.";
		else {
			string out = B + "/" + b; if (mkdir(out.c_str(), 0755)) end = "Couldn't make a folder on the USB drive."; 
			else {
				walk(A, "", out, true); note("Finishing... don't pull the drive out yet"); 
				if (bad.size()) { FILE *l = fopen((out + "/files that didn't copy.txt").c_str(), "w"); if (l) { for (auto &x : bad) fprintf(l, "%s\r\n", x.c_str()); fclose(l); } }
				sync(); end = string(quit ? "Stopped. " : "Done. ") + std::to_string(copied) + " of " + std::to_string(files) + " files are in \"" + b + "\" on the USB drive.";
				if (bad.size()) end += " The others are listed in there in \"files that didn't copy\".";
			}
		}
		busy = false; go->label("Copy my files"); from->activate(); to->activate(); if (!quit && copied) ((Bar *)bar)->f = 1; else ((Bar *)bar)->f = 0; note(end);
	}
};
