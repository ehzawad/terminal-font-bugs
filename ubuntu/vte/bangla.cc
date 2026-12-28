/*
 * This library is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Lesser General Public License as published
 * by the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This library is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public License
 * along with this library.  If not, see <https://www.gnu.org/licenses/>.
 */

#include "config.h"

#include <algorithm>
#include <limits>

#include <fcntl.h>
#include <unistd.h>

#include <fontconfig/fontconfig.h>
#include <hb.h>
#include <hb-aat.h>
#include <hb-ot.h>
#include <pango/pangofc-fontmap.h>

#include "bangla.hh"
#include "cairo-glue.hh"
#include "drawing-context.hh"
#include "glib-glue.hh"
#include "pango-glue.hh"

/* The font that fits words to columns. It is made for this file alone: other
 * programs would draw it wrong, because Pango turns its steps back into steps
 * forward. That is why it is not installed among the fonts of the system, and
 * why the words are shaped with HarfBuzz here and not with Pango.
 */
#ifndef VTE_BANGLA_FONT
#define VTE_BANGLA_FONT "/usr/local/share/bangla-terminal/BanglaTerminal.ttf"
#endif

/* How much a word may be widened if its font does not fit the columns. */
#define WIDEN_MAX (1.2)

/* How much memory the words of a terminal may take before those that are not on the screen are forgotten. */
#define SIZE_MAX_KEPT (size_t{2} << 20)

namespace vte::bangla {

namespace {

struct OwnFont {
        hb_font_t* font;        /* measures in units of the design */
        double units_per_em;
        double column;          /* units per column */
        double line;            /* upper edge of the line along the top */
        double margin;          /* the box of a letter is that much bigger on every side */
        PangoFontMap* map;      /* knows this font only */
};

OwnFont const*
load_own_font()
{
        auto path = g_getenv("BANGLA_TERMINAL_FONT");
        if (path == nullptr || *path == '\0')
                path = VTE_BANGLA_FONT;

        /* Keep the file open and use it by its number, so that an update that
         * puts a new file in its place cannot mix up the glyphs of the two. */
        auto const fd = open(path, O_RDONLY | O_CLOEXEC);
        if (fd == -1)
                return nullptr;
        auto const own_path = vte::glib::take_string(g_strdup_printf("/proc/self/fd/%d", fd));

        auto const blob = hb_blob_create_from_file(own_path.get());
        auto const face = hb_face_create(blob, 0);
        hb_blob_destroy(blob);
        auto const font = hb_font_create(face);

        auto own = OwnFont{font, double(hb_face_get_upem(face)), 0., 0., 0., nullptr};

        /* Without the rules that join the letters, as in a file that was cut off, any other font is better. */
        auto zero = hb_codepoint_t{};
        if (hb_aat_layout_has_substitution(face) &&
            hb_font_get_nominal_glyph(font, 0x09e6 /* the digit 0 */, &zero))
                own.column = hb_font_get_glyph_h_advance(font, zero);
        auto line = hb_position_t{};
        if (hb_ot_metrics_get_position(font, HB_OT_METRICS_TAG_CAP_HEIGHT, &line))
                own.line = line;
        auto empty = hb_codepoint_t{};
        auto box = hb_glyph_extents_t{};
        if (hb_font_get_nominal_glyph(font, 0xe001 /* a box without a letter */, &empty) &&
            hb_font_get_glyph_extents(font, empty, &box))
                own.margin = box.width / 2.;
        hb_face_destroy(face);

        auto const config = FcConfigCreate();
        if (own.column > 0. &&
            FcConfigAppFontAddFile(config, reinterpret_cast<FcChar8 const*>(own_path.get()))) {
                /* There is one weight, so make bold and italic from it. */
                FcConfigParseAndLoadFromMemory(config, reinterpret_cast<FcChar8 const*>
                        ("<fontconfig>"
                         "<match target=\"font\"><test name=\"weight\" compare=\"less_eq\"><const>medium</const></test>"
                         "<test target=\"pattern\" name=\"weight\" compare=\"more_eq\"><const>bold</const></test>"
                         "<edit name=\"embolden\" mode=\"assign\"><bool>true</bool></edit></match>"
                         "<match target=\"font\"><test name=\"slant\"><const>roman</const></test>"
                         "<test target=\"pattern\" name=\"slant\" compare=\"not_eq\"><const>roman</const></test>"
                         "<edit name=\"matrix\" mode=\"assign\"><times><name>matrix</name><matrix>"
                         "<double>1</double><double>0.2</double><double>0</double><double>1</double>"
                         "</matrix></times></edit></match>"
                         "</fontconfig>"), FcFalse);
                own.map = pango_cairo_font_map_new_for_font_type(CAIRO_FONT_TYPE_FT);
                if (own.map != nullptr)
                        pango_fc_font_map_set_config(PANGO_FC_FONT_MAP(own.map), config);
        }
        FcConfigDestroy(config);

        if (own.map == nullptr) {
                hb_font_destroy(font);
                close(fd);
                return nullptr;
        }

        return new OwnFont{own};
}

OwnFont const*
own_font()
{
        static auto const font = load_own_font();  /* stays for the life of the process */
        return font;
}

/* Is @cell part of the same syllable as the cell @before it? Then one drawing shows both. */
bool
continues_syllable(std::string_view before,
                   std::string_view cell)
{
        switch (g_utf8_get_char(cell.data())) {
        case 0x09be: case 0x09bf: case 0x09c0: case 0x09c7: case 0x09c8:
        case 0x09cb: case 0x09cc: case 0x09d7: /* vowel signs */
                return true;
        default:
                if (before.ends_with("\u200d"))
                        before.remove_suffix(3);
                return before.ends_with("\u09cd"); /* hasanta */
        }
}

/* Adds the characters of @str to @buffer, each with its place in @str. */
void
add_characters(hb_buffer_t* buffer,
               std::string_view str)
{
        auto const end = str.data() + str.size();
        auto before = gunichar{0};
        for (auto p = str.data(); p < end; ) {
                auto const c = g_utf8_get_char(p);
                auto const next = g_utf8_next_char(p);

                /* Some keyboards put an invisible joiner between a letter and a following য, র or ব that
                 * hangs on it (মধ‍্যে). It changes nothing there, except between র and য (র‍্যাব). */
                if (is_joiner(c) && before != 0x09b0 && before != 0x09f0 &&
                    next < end && g_utf8_get_char(next) == 0x09cd /* hasanta */ &&
                    g_utf8_next_char(next) < end) {
                        auto const after = g_utf8_get_char(g_utf8_next_char(next));
                        if (after == 0x09af || after == 0x09b0 || after == 0x09ac) {
                                p = next;
                                continue;
                        }
                }

                hb_buffer_add(buffer, c, p - str.data());
                before = c;
                p = next;
        }
}

} // anonymous namespace

PangoGlyphString
Text::Part::string(std::pair<size_t, size_t>& range) const noexcept
{
        auto const n = glyphs.size();
        auto const first = std::min(range.first, n), end = std::min(range.second, n);
        range = {range.first - first, range.second - end};
        return PangoGlyphString{
                .num_glyphs = first < end ? int(end - first) : 0,
                .glyphs = const_cast<PangoGlyphInfo*>(glyphs.data() + first),
                .log_clusters = nullptr
        };
}

std::pair<size_t, size_t>
Text::glyphs(size_t first,
             size_t last) const noexcept
{
        if (seen.empty())
                return {0, std::numeric_limits<size_t>::max()};

        auto range = seen[first];
        for (auto i = first + 1; i <= last; ++i) {
                range.first = std::min(range.first, seen[i].first);
                range.second = std::max(range.second, seen[i].second);
        }
        return range;
}

size_t
Text::size() const noexcept
{
        auto size = sizeof(Text) + 200 + edges.size() * (sizeof(edges[0]) + sizeof(seen[0]) + 3);
        for (auto const& part : parts)
                size += part.glyphs.size() * sizeof(part.glyphs[0]);
        return size;
}

int
Word::edge(long col) const noexcept
{
        auto const left = std::min(x, text_x + text->edges.front());
        auto const right = std::max(x + int(end - start) * column_width, text_x + text->edges.back());
        if (col <= start)
                return left;
        if (col >= end)
                return right;
        return std::clamp(text_x + text->edges[col - start], left, right);
}

std::pair<int, int>
Word::letter(long col) const noexcept
{
        auto left = edge(col), right = edge(col + 1);
        /* without the room that a word leaves free */
        if (col == start)
                left = std::clamp(text_x + text->edges.front(), left, std::max(left, right - 1));
        if (col + 1 == end)
                right = std::clamp(text_x + text->edges.back(), std::min(left + 1, right), right);
        return {left, right};
}

long
Word::column(int pos) const noexcept
{
        auto col = start;
        while (col + 1 < end && pos >= edge(col + 1))
                ++col;
        return col;
}

void
Word::align(Side side) noexcept
{
        auto const left = text->edges.front(), right = text->edges.back();
        auto const width = int(end - start) * column_width;
        auto const margin = std::clamp((width - (right - left)) / 2, 0, column_width / 12);
        auto const to_left = margin - left, to_right = width - margin - right;
        text_x = x + (side == Side::eLEFT ? to_left : side == Side::eRIGHT ? to_right : (to_left + to_right) / 2);
}

/* What the fonts make of a word, before it is fitted to its columns. */
struct Shaper::Shape {
        std::vector<unsigned> const& cells;
        Text text{};
        double width{0.};
        std::vector<std::pair<double, double>> ink;     /* of the characters of every cell */
        std::vector<std::pair<double, double>> glyphs{};  /* the ink of every glyph */

        Shape(std::vector<unsigned> const& c)
                : cells{c},
                  ink(c.size(), {std::numeric_limits<double>::max(), std::numeric_limits<double>::lowest()})
        {
        }

        void add_ink(unsigned at, double left, double right)
        {
                auto const cell = std::upper_bound(cells.begin(), cells.end(), at) - cells.begin();
                auto& range = ink[std::max(cell, decltype(cell){1}) - 1];
                range.first = std::min(range.first, left);
                range.second = std::max(range.second, right);
        }

        void fit(int column_width);
        void find_edges(std::string_view str, int column_width);
        void find_glyphs(int column_width);
};

void
Shaper::Shape::fit(int column_width)
{
        /* The word ends where its columns end, until align() finds a better place. */
        auto const room = double(cells.size()) * column_width;
        auto left = width;
        for (auto const& [l, r] : ink)
                left = std::min(left, l);
        left = std::max(left, 0.);

        /* GTK 4 keeps pictures of the letters for every stretch, so there should be few. */
        auto const rounded = [](double stretch) noexcept { return std::floor(stretch * 64. + .1) / 64.; };

        if (width > room && width - left > room) {
                text.stretch = rounded(room / (width - left));
                text.x = -left * text.stretch;
        } else {
                if (width > 0. && width < room)
                        text.stretch = rounded(std::min(room / width, WIDEN_MAX));
                text.x = room - width * text.stretch;
        }
        if (std::abs(text.x) < .01)     /* an error of rounding */
                text.x = 0.;
}

void
Shaper::Shape::find_edges(std::string_view str,
                          int column_width)
{
        struct Syllable {
                size_t end;             /* cells before this one */
                double left, right;
        };
        auto syllables = std::vector<Syllable>{};

        auto const n = cells.size();
        auto const cell_str = [&](size_t i) { return str.substr(cells[i], (i + 1 < n ? cells[i + 1] : str.size()) - cells[i]); };
        for (auto i = size_t{0}; i < n; ) {
                auto s = Syllable{i, ink[i].first, ink[i].second};
                while (++s.end < n && continues_syllable(cell_str(s.end - 1), cell_str(s.end))) {
                        s.left = std::min(s.left, ink[s.end].first);
                        s.right = std::max(s.right, ink[s.end].second);
                }
                i = s.end;
                if (s.left < s.right)
                        syllables.push_back(s);
                else if (!syllables.empty())    /* nothing to see: leave it to its neighbour */
                        syllables.back().end = s.end;
        }

        text.edges.reserve(n + 1);
        if (syllables.empty()) {
                for (auto i = size_t{0}; i <= n; ++i)
                        text.edges.push_back(int(i) * column_width);
                return;
        }

        /* Two syllables meet in the middle, and the cells of a syllable share it evenly. */
        auto const at = [&](double x) {
                auto const edge = int(std::lround(text.x + x * text.stretch));
                return text.edges.empty() ? edge : std::max(edge, text.edges.back());
        };
        auto i = size_t{0};
        for (auto s = syllables.begin(); s != syllables.end(); ++s) {
                auto const left = s == syllables.begin() ? s->left : (std::prev(s)->right + s->left) / 2.;
                auto const right = std::next(s) == syllables.end() ? s->right : (s->right + std::next(s)->left) / 2.;
                auto const first = i;
                for (; i < s->end; ++i)
                        text.edges.push_back(at(left + (right - left) * double(i - first) / double(s->end - first)));
        }
        text.edges.push_back(at(syllables.back().right));
}

void
Shaper::Shape::find_glyphs(int column_width)
{
        auto const& edges = text.edges;
        auto const n = cells.size();
        text.seen.assign(n, {glyphs.size(), 0});
        for (auto i = size_t{0}; i < glyphs.size(); ++i) {
                /* Bold and slanted letters reach further than the font says, but not by a column. */
                auto const left = text.x + glyphs[i].first * text.stretch - column_width;
                auto const right = text.x + glyphs[i].second * text.stretch + column_width;
                auto cell = size_t(std::upper_bound(edges.begin() + 1, edges.end() - 1, left) - edges.begin()) - 1;
                do {
                        auto& range = text.seen[cell];
                        range.first = std::min(range.first, i);
                        range.second = i + 1;
                } while (++cell < n && edges[cell] < right);
        }
}

bool
Shaper::shape_with_own_font(std::string_view str,
                            unsigned room,
                            unsigned style,
                            PangoContext* context,
                            Shape& shape)
{
        auto const own = own_font();
        if (own == nullptr)
                return false;

        auto const scale = m_font_width / own->column;  /* pixels per unit */

        if (!m_fonts[style]) {
                auto const own_context = vte::glib::take_ref(pango_font_map_create_context(own->map));
                auto const options = vte::take_freeable(cairo_font_options_create());
                if (auto const terminal_options = pango_cairo_context_get_font_options(context))
                        cairo_font_options_merge(options.get(), terminal_options);
                /* The parts of a word have to meet exactly. */
                cairo_font_options_set_hint_metrics(options.get(), CAIRO_HINT_METRICS_OFF);
                cairo_font_options_set_hint_style(options.get(), CAIRO_HINT_STYLE_NONE);
                pango_cairo_context_set_font_options(own_context.get(), options.get());
                pango_context_set_round_glyph_positions(own_context.get(), false);

                auto const desc = vte::take_freeable(pango_font_description_from_string("Bangla Terminal"));
                pango_font_description_set_absolute_size(desc.get(), own->units_per_em * scale * PANGO_SCALE);
                if (style & VTE_DRAW_BOLD)
                        pango_font_description_set_weight(desc.get(), PANGO_WEIGHT_BOLD);
                if (style & VTE_DRAW_ITALIC)
                        pango_font_description_set_style(desc.get(), PANGO_STYLE_ITALIC);
                m_fonts[style] = vte::glib::take_ref(pango_font_map_load_font(own->map, own_context.get(), desc.get()));
                if (!m_fonts[style])
                        return false;
        }

        auto const buffer = hb_buffer_create();
        add_characters(buffer, str);
        for (auto i = 0u; i < room; ++i)  /* the font uses them if the letters are crowded */
                hb_buffer_add(buffer, 0xe000, str.size());
        hb_buffer_set_content_type(buffer, HB_BUFFER_CONTENT_TYPE_UNICODE);
        hb_buffer_set_direction(buffer, HB_DIRECTION_LTR);
        hb_buffer_set_script(buffer, HB_SCRIPT_BENGALI);
        hb_buffer_set_language(buffer, hb_language_from_string("bn", 2));
        hb_buffer_set_cluster_level(buffer, HB_BUFFER_CLUSTER_LEVEL_CHARACTERS);
        hb_buffer_set_flags(buffer, HB_BUFFER_FLAG_PRESERVE_DEFAULT_IGNORABLES); /* the font takes care of the joiners */
        hb_shape(own->font, buffer, nullptr, 0);

        auto n = 0u;
        auto const infos = hb_buffer_get_glyph_infos(buffer, &n);
        auto const positions = hb_buffer_get_glyph_positions(buffer, &n);
        auto part = Text::Part{vte::glib::make_ref(m_fonts[style].get()), {}};
        auto complete = true;
        auto pen = 0.;
        for (auto i = 0u; i < n; ++i) {
                auto const glyph = infos[i].codepoint;
                if (glyph == 0) {  /* a character that this font does not have */
                        complete = false;
                        break;
                }

                auto ink = hb_glyph_extents_t{};
                auto const x = pen + positions[i].x_offset;
                if (hb_font_get_glyph_extents(own->font, glyph, &ink) && ink.width != 0 && ink.height != 0) {
                        auto info = PangoGlyphInfo{};
                        info.glyph = glyph;
                        info.geometry.x_offset = std::lround(x * scale * PANGO_SCALE);
                        info.geometry.y_offset = std::lround(-positions[i].y_offset * scale * PANGO_SCALE);
                        info.attr.is_cluster_start = 1;
                        part.glyphs.push_back(info);
                        auto const left = (x + ink.x_bearing + own->margin) * scale;
                        auto const right = left + (ink.width - 2. * own->margin) * scale;
                        shape.add_ink(infos[i].cluster, left, right);
                        shape.glyphs.emplace_back(left, right);
                }
                pen += positions[i].x_advance;
        }
        hb_buffer_destroy(buffer);

        if (!complete)
                return false;

        shape.width = pen * scale;
        shape.text.line = own->line * scale;
        if (style & VTE_DRAW_BOLD)  /* FreeType lets bold letters grow upwards by this much */
                shape.text.line += own->units_per_em * scale / 24.;
        shape.text.parts.push_back(std::move(part));
        return true;
}

void
Shaper::shape_with_any_font(std::string_view str,
                            PangoContext* context,
                            Shape& shape)
{
        auto const layout = vte::glib::take_ref(pango_layout_new(context));
        pango_layout_set_text(layout.get(), str.data(), str.size());

        auto pen = 0;
        auto const line = pango_layout_get_line_readonly(layout.get(), 0);
        for (auto run = line ? line->runs : nullptr; run != nullptr; run = run->next) {
                auto const item = reinterpret_cast<PangoGlyphItem const*>(run->data);
                if (item->item->analysis.font == nullptr)
                        continue;

                auto part = Text::Part{vte::glib::make_ref(item->item->analysis.font), {}};
                for (auto i = 0; i < item->glyphs->num_glyphs; ++i) {
                        auto info = item->glyphs->glyphs[i];
                        shape.add_ink(item->item->offset + item->glyphs->log_clusters[i],
                                      double(pen) / PANGO_SCALE, double(pen + info.geometry.width) / PANGO_SCALE);
                        info.geometry.x_offset += pen;
                        pen += info.geometry.width;
                        info.geometry.width = 0;
                        part.glyphs.push_back(info);
                }
                shape.text.parts.push_back(std::move(part));
        }
        shape.width = double(pen) / PANGO_SCALE;
}

Text const*
Shaper::shape(std::string_view str,
              std::vector<unsigned> const& cells,
              unsigned room,
              unsigned style,
              PangoContext* context)
{
        auto const columns = cells.size();
        auto key = std::string{str};
        key.push_back(char(style));
        key.push_back(char(room));
        key.append(reinterpret_cast<char const*>(&columns), sizeof(columns));

        if (auto const known = m_texts.find(key); known != m_texts.end()) {
                known->second.time = m_time;
                return &known->second;
        }

        auto const finish = [&](Shape& shape) {
                shape.fit(m_column_width);
                shape.find_edges(str, m_column_width);
                if (shape.glyphs.size() > 40)  /* it is worth it, see Text::glyphs() */
                        shape.find_glyphs(m_column_width);
                shape.text.time = m_time;
                m_size += shape.text.size();
                return &m_texts.emplace(std::move(key), std::move(shape.text)).first->second;
        };

        if (auto shape = Shape{cells}; shape_with_own_font(str, room, style, context, shape))
                return finish(shape);

        auto shape = Shape{cells};
        shape_with_any_font(str, context, shape);
        return finish(shape);
}

void
Shaper::trim()
{
        if (m_size > std::max(m_size_max, SIZE_MAX_KEPT)) {
                std::erase_if(m_texts, [&](auto const& text) { return text.second.time != m_time; });
                m_size = 0;
                for (auto const& text : m_texts)
                        m_size += text.second.size();
                m_size_max = 2 * m_size;  /* a big window may need more */
        }
        ++m_time;
}

} // namespace vte::bangla
