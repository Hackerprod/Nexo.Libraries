// Exportación literal de la matriz V3, incluidos los saltos dentro de las cadenas.
#include "media_v3_cases.h"
#include "codec.h"
#include <iostream>

int main() {
    for (int width : {320, 800}) {
        const auto rows = media_v3::cases(float(width), 600);
        if (rows.size() != 5279) return 1;
        for (const auto& row : rows) std::cout << width << ' ' << encode(row.query) << '\n';
    }
    return !std::cout;
}
