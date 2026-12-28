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

#pragma once

#include <cmath>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

#include <pango/pangocairo.h>

#include "refptr.hh"

/* Bangla letters join, change places and share one line along the top across the
 * cells of a word. So a word is shaped as a whole and drawn over the columns of
 * all its characters. The cells keep their characters, and nothing changes for
 * the programs in the terminal. Colours, highlights, the cursor and the mouse go
 * by the place where the letters of a cell are drawn, not by its column.
 */

namespace vte::bangla {

/* Letters, signs and digits; and the full stops, which other scripts use too. */
inline constexpr bool is_letter(char32_t c) noexcept { return c >= 0x0980 && c <= 0x09ff; }
inline constexpr bool is_digit(char32_t c) noexcept { return c >= 0x09e6 && c <= 0x09ef; }
inline constexpr bool is_danda(char32_t c) noexcept { return c == 0x0964 || c == 0x0965; }
inline constexpr bool is_joiner(char32_t c) noexcept { return c == 0x200c || c == 0x200d; }

/* A word, ready to be drawn. Distances are in pixels from the start of its columns. */
struct Text {
        struct Part {
                vte::glib::RefPtr<PangoFont> font;
                std::vector<PangoGlyphInfo> glyphs;  /* x_offset counts from the start of the word; no widths */

                /* The glyphs in @range, to be drawn; after that, @range counts from the next part on. */
                PangoGlyphString string(std::pair<size_t, size_t>& range) const noexcept;
        };

        std::vector<Part> parts{};
        double x{0.};                                /* where the drawing starts */
        double stretch{1.};                          /* sideways */
        double line{0.};                             /* height of the upper edge of the line along the top */
        std::vector<int> edges{};                    /* where the letters of each column start, and where the last ones end */
        std::vector<std::pair<size_t, size_t>> seen{};  /* the glyphs that reach into each column: the first, and the one after the last; empty if not known */
        unsigned time{0};                            /* of its last use, see Shaper::trim() */

        /* The glyphs, counted over all parts, that are to be drawn for the columns from @first to @last. */
        std::pair<size_t, size_t> glyphs(size_t first, size_t last) const noexcept;

        /* About how much memory this takes. */
        size_t size() const noexcept;

        /* How far to move the drawing so that the line starts at a full pixel. */
        double offset(int scale_factor) const noexcept
        {
                return line - std::round(line * scale_factor) / scale_factor;
        }
};

/* A word in a row: the cells from @start to before @end, whose columns begin at @x. */
struct Word {
        long start{0};
        long end{0};
        int x{0};
        int column_width{0};
        int text_x{0};
        Text const* text{nullptr};

        explicit operator bool() const noexcept { return text != nullptr; }

        /* Where the part of cell @col starts. All parts together are as wide as the
         * columns, or a bit wider if a letter hangs over a blank beside the word. */
        int edge(long col) const noexcept;
        /* Where the letter of cell @col starts and ends. */
        std::pair<int, int> letter(long col) const noexcept;
        /* The cell whose part is at @pos. */
        long column(int pos) const noexcept;

        enum class Side { eLEFT, eRIGHT, eBOTH };
        /* Moves the drawing to a side of the columns, or to their middle. */
        void align(Side side) noexcept;
};

class Shaper {
public:
        /* The width of a character of the terminal's font, and of a column. */
        Shaper(int font_width, int column_width) noexcept
                : m_font_width{font_width}, m_column_width{column_width} { }

        /* @cells says where the characters of each column start in @str, @context
         * has the terminal's own font. If the letters are crowded, they may take
         * @room more quarters of a column. The result is valid until trim(). */
        Text const* shape(std::string_view str,
                          std::vector<unsigned> const& cells,
                          unsigned room,
                          unsigned style,
                          PangoContext* context);

        /* To be called before every drawing, when no Text is in use. If they take a lot of
         * memory, this forgets those that the last drawing did not need. */
        void trim();

private:
        struct Shape;

        bool shape_with_own_font(std::string_view str,
                                 unsigned room,
                                 unsigned style,
                                 PangoContext* context,
                                 Shape& shape);
        void shape_with_any_font(std::string_view str,
                                 PangoContext* context,
                                 Shape& shape);

        int m_font_width;
        int m_column_width;
        vte::glib::RefPtr<PangoFont> m_fonts[4]{};
        std::unordered_map<std::string, Text> m_texts{};
        size_t m_size{0};
        size_t m_size_max{0};
        unsigned m_time{0};
};

} // namespace vte::bangla
