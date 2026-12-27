// Solo para pruebas. Se compila con las fuentes del clon de referencia.
#include "layout/box_model.h"
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <initializer_list>

void dump(aether_rectf r) {
    std::cout << r.x << ' ' << r.y << ' ' << r.width << ' ' << r.height << '\n';
}

void edges(aether_thicknessf t) {
    std::cout << t.left << ' ' << t.top << ' ' << t.right << ' ' << t.bottom << '\n';
}

void resolved(float x) {
    std::cout << 'b' << std::isfinite(x) << ' ' << (std::isfinite(x) ? x : 0.f) << '\n';
}

void decoration(aether_thicknessf p, aether_thicknessf border) {
    std::cout << 'b' << aether_box_has_before_decoration(p, border)
              << " b" << aether_box_has_after_decoration(p, border) << '\n';
}

void geometry() {
    aether_rectf r{1, 2, 4, 6};
    for (float x : {1, 5, 0, 6}) for (float y : {2, 8, 1, 9}) {
        std::cout << 'b' << int(aether_rectf_contains(r, {x, y})) << '\n';
    }
    auto point = aether_rectf_from_edges(1, 2, 1, 2);
    dump(point);
    std::cout << 'b' << int(aether_rectf_contains(point, {1, 2})) << '\n';
    dump(aether_rectf_from_edges(5, 2, 1, 8));
    dump(aether_rectf_from_edges(1, 8, 5, 2));
    dump(aether_rectf_deflate(r, {3, 1, 2, 4}));
    dump(aether_rectf_inflate(r, -5));
    dump(aether_rectf_offset(r, -.25f, 1.75f));
}

constexpr float limit = std::numeric_limits<float>::max();

void lengths() {
    for (unsigned scale : {0, 4}) {
        for (auto l : std::initializer_list<aether_css_length>{
                 {0, AETHER_CSS_UNIT_AUTO}, {0, AETHER_CSS_UNIT_PX}, {-999, AETHER_CSS_UNIT_PX},
                 {25, AETHER_CSS_UNIT_PERCENT}, {25, AETHER_CSS_UNIT_VW}, {25, AETHER_CSS_UNIT_VH},
                 {25, AETHER_CSS_UNIT_VMIN}, {25, AETHER_CSS_UNIT_VMAX}, {NAN, AETHER_CSS_UNIT_PX}}) {
            resolved(aether_css_length_resolve_scaled(l, 0, 15, 16, 1024, 768, scale));
        }
    }
    for (auto l : std::initializer_list<aether_css_length>{
             {limit, AETHER_CSS_UNIT_PX}, {-limit, AETHER_CSS_UNIT_PX},
             {50, AETHER_CSS_UNIT_PERCENT}, {100, AETHER_CSS_UNIT_PERCENT},
             {25, AETHER_CSS_UNIT_VMIN}, {25, AETHER_CSS_UNIT_VMAX}}) {
        resolved(aether_css_length_resolve_scaled(l, limit, limit, 16, NAN, 768, 8));
    }
    resolved(aether_css_length_resolve_scaled(
        {limit, AETHER_CSS_UNIT_LINEAR, 0, -2, 1, 0, 0}, limit, limit, 16, 1024, 768, 8));
}

void boxes() {
    aether::style::StyleScalars style{};
    style.font_size = 15;
    style.border_width = {{1, AETHER_CSS_UNIT_PX}, {2, AETHER_CSS_UNIT_PX},
                          {3, AETHER_CSS_UNIT_PX}, {4, AETHER_CSS_UNIT_PX}};
    style.border_styles = {AETHER_BORDER_STYLE_NONE, AETHER_BORDER_STYLE_SOLID,
                           AETHER_BORDER_STYLE_HIDDEN, AETHER_BORDER_STYLE_SOLID};
    auto border = aether_resolve_border_edges(style, 320, 16, 768, 1024);
    edges(border);
    decoration({}, border);
    decoration(aether_resolve_box_edges(style.border_width, 320, 15, 16, 768, 1024, false), {});
    style.border_width = {{limit, AETHER_CSS_UNIT_EM}, {0, AETHER_CSS_UNIT_AUTO},
                          {-limit, AETHER_CSS_UNIT_REM}, {-3, AETHER_CSS_UNIT_PX}};
    style.border_styles = {AETHER_BORDER_STYLE_SOLID, AETHER_BORDER_STYLE_SOLID,
                           AETHER_BORDER_STYLE_SOLID, AETHER_BORDER_STYLE_SOLID};
    edges(aether_resolve_box_edges(style.border_width, 320, 15, 16, 768, 1024, true));
    edges(aether_resolve_border_edges(style, 320, 16, 768, 1024));
    for (float used : {10, 20, 30}) {
        auto m = aether_resolve_auto_margin_pair(20, used, 0, 0, true, true);
        std::cout << m.before << ' ' << m.after << '\n';
    }
    for (float used : {-limit, NAN}) for (bool right : {false, true}) {
        auto m = aether_resolve_auto_margin_pair(limit, used, 0, -2, true, right);
        std::cout << m.before << ' ' << m.after << '\n';
    }
}

int main() {
    std::cout << std::setprecision(std::numeric_limits<float>::max_digits10);
    aether_thicknessf t{3, 8, 2, 7};
    std::cout << aether_thicknessf_horizontal(t) << ' ' << aether_thicknessf_vertical(t) << '\n';
    for (float a = -12; a < 33; ++a) {
        auto r = aether_rectf_from_edges(-2, 1, a, 30);
        dump(r);
        dump(aether_rectf_deflate(r, t));
        dump(aether_rectf_inflate(r, a));
        dump(aether_rectf_offset(r, a, -a));
        for (float b = -8; b < 17; ++b) {
            std::cout << 'b' << int(aether_rectf_contains(r, {b, a})) << ' '
                      << aether_collapse_adjoining_margins(a, b) << ' '
                      << aether_next_block_margin_box_y(40, a, b) << '\n';
            for (bool left : {false, true}) for (bool right : {false, true}) {
                auto m = aether_resolve_auto_margin_pair(27, a, a, b, left, right);
                std::cout << m.before << ' ' << m.after << '\n';
            }
        }
        for (unsigned scale : {2, 4, 5, 8}) {
            for (int u = AETHER_CSS_UNIT_AUTO; u <= AETHER_CSS_UNIT_VMAX; ++u) {
                aether_css_length l{a, aether_css_unit_t(u), 25, -2, 1, 2, -1};
                auto x = aether_css_length_resolve_scaled(l, 320, 15, 16, 768, 1024, scale);
                resolved(x);
            }
            // La API de cajas de referencia espera los px ya escalados.
            aether_css_edges e{{a * scale / 4, AETHER_CSS_UNIT_PX}, {a, AETHER_CSS_UNIT_PERCENT},
                               {0, AETHER_CSS_UNIT_AUTO}, {-a, AETHER_CSS_UNIT_EM}};
            auto p = aether_resolve_box_edges(e, 320, 15, 16, 768, 1024, false);
            edges(p);
            edges(aether_resolve_box_edges(e, 320, 15, 16, 768, 1024, true));
            aether::style::StyleScalars style{};
            style.font_size = 15;
            style.border_width = e;
            style.border_styles = {AETHER_BORDER_STYLE_SOLID, AETHER_BORDER_STYLE_HIDDEN,
                                   AETHER_BORDER_STYLE_SOLID, AETHER_BORDER_STYLE_SOLID};
            auto border = aether_resolve_border_edges(style, 320, 16, 768, 1024);
            edges(border);
            decoration(p, border);
        }
    }
    geometry();
    lengths();
    boxes();
    for (float x : {0.f, -0.f}) {
        for (auto u : {AETHER_CSS_UNIT_VMIN, AETHER_CSS_UNIT_VMAX}) {
            resolved(aether_css_length_resolve_scaled({100, u}, x, x, x, x, -x, 4));
        }
    }
}
