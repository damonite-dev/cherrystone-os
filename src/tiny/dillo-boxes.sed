/^int main(/i\
static void tiny_box(int x, int y, int w, int h, Fl_Color)\
{\
   fl_rectf(x, y, w, h, fl_rgb_color(0xe3, 0xe6, 0xe8));\
}\
static void tiny_line(int x, int y, int w, int h, Fl_Color c)\
{\
   fl_rectf(x, y, w, h, c);\
   fl_color(fl_rgb_color(0x9a, 0xa0, 0xa6));\
   fl_rect(x, y, w, h);\
}\

/Fl::scheme(prefs.theme/a\
   Fl::set_boxtype(FL_UP_BOX, tiny_box, 2, 2, 4, 4);\
   Fl::set_boxtype(FL_DOWN_BOX, tiny_line, 3, 2, 6, 4);\
   Fl::set_boxtype(FL_THIN_UP_BOX, tiny_box, 1, 1, 2, 2);\
   Fl::set_boxtype(FL_THIN_DOWN_BOX, tiny_line, 1, 1, 2, 2);
