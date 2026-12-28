// Misma carga que primitives.n sin bibliotecas de expresiones regulares.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;
using I = int64_t;
using Clock = chrono::steady_clock;

static I linear(const string &s, char key, I at, I end, bool all) {
    I total = 0;
    while (at < end) {
        while (at < end && s.at(at) != key) ++at;
        if (!all) return at < end ? at : I(s.size());
        if (at == end) break;
        total += at;
        ++at;
    }
    return total;
}

static I native(const string &s, char key, I at, I end, bool all) {
    I total = 0;
    while (at < end) {
        auto found = static_cast<const char *>(memchr(s.data() + at, key, end - at));
        if (!found) return all ? total : I(s.size());
        at = found - s.data();
        if (!all) return at;
        total += at;
        ++at;
    }
    return total;
}

static I read_cells(const string &s, const vector<I> &cells, I from) {
    I total = 0;
    for (I i = from; i < I(s.size()); ++i) total += cells.at(s[i] - 32);
    return total;
}

static I update_cells(const string &s, vector<I> &cells, I from) {
    fill(cells.begin(), cells.end(), 0);
    I total = 0;
    for (I i = from; i < I(s.size()); ++i) total += ++cells.at(s[i] - 32);
    return total;
}

static I allocate(const string &s, bool push) {
    const auto index = s.at(0) - 32;
    vector<I> cells;
    if (push) {
        cells.reserve(s.size());
        for (size_t i = 0; i < s.size(); ++i) cells.push_back(0);
    } else {
        cells = vector<I>(s.size(), 0);
    }
    cells.at(index) = 8;
    asm volatile("" : : "r"(cells.data()) : "memory");
    return cells.at(index) + cells.at(cells.size() - 1);
}

static void batch(const string &op, const string &doc, const string &keys, I n) {
    vector<I> cells(64);
    for (I i = 0; i < 64; ++i) cells[i] = i*i + 7;
    I total = 0;
    I from = op.compare(0, 6, "plain.") == 0 ? 0 : 1;
    bool all = op.compare(0, 7, "sparse.") == 0;
    const I end = op.compare(0, 8, "bounded.") == 0 ? doc.size() - 2 : doc.size();
    bool use_native = op.find(".native") != string::npos;
    const bool fill = op == "list.fill", push = op == "list.push";
    auto start = Clock::now();
    if (fill || push) {
        for (I i = 0; i < n; ++i) total += allocate(doc, push);
    } else {
        for (I i = 0; i < n; ++i) {
            // Impide reutilizar un recorrido entre iteraciones sin añadir E/S.
            asm volatile("" : : "r"(doc.data()) : "memory");
            char key = keys.at(2 * (total % 2));
            if (op == "list.read") total += read_cells(doc, cells, total % 2);
            else if (op == "list.write") total += update_cells(doc, cells, total % 2);
            else if (op == "resume.slice") total += 1 + native(doc.substr(1), key, 0, doc.size() - 1, false);
            else if (use_native) total += native(doc, key, from, end, all);
            else total += linear(doc, key, from, end, all);
        }
    }
    auto ns = chrono::duration_cast<chrono::nanoseconds>(Clock::now() - start).count();
    cout << ns << ' ' << total << " 0 0" << endl;
}

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    ifstream file(argv[3], ios::binary);
    if (!file) throw runtime_error("no se pudo leer el corpus");
    string doc{istreambuf_iterator<char>(file), {}};
    cout << "READY" << endl;
    I n;
    while (cin >> n && n) batch(argv[1], doc, argv[2], n);
}
