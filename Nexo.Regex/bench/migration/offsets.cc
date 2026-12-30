// Oráculo de pruebas. El texto completo se mantiene en cada Match de RE2.
#include <re2/re2.h>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;
using Row = vector<long long>;

static string decode(const string &s) {
    string out;
    auto digit = [](char c) {return c <= '9' ? c - '0' : c - 'a' + 10;};
    for (size_t p = 0; p < s.size(); p += 2)
        out.push_back(char(16 * digit(s[p]) + digit(s.at(p + 1))));
    return out;
}

static bool boundary(const string &doc, size_t at) {
    return at == doc.size() || (at < doc.size() && (doc[at] & 192) != 128);
}

static void show(const Row &row) {
    cout << '[';
    for (size_t i = 0; i < row.size(); ++i) cout << (i ? "," : "") << row[i];
    cout << ']';
}

static void check(const string &p, const string &doc) {
    RE2 regex(p);
    if (!regex.ok()) throw runtime_error(p);
    const int groups = regex.NumberOfCapturingGroups();
    vector<re2::StringPiece> pieces(groups + 1);
    bool full = regex.Match(doc, 0, doc.size(), RE2::ANCHOR_BOTH, pieces.data(), pieces.size());
    // Buscar desde i equivale al primer éxito anclado en una frontera j >= i.
    vector<Row> matches(doc.size() + 1);
    for (size_t at = 0; at <= doc.size(); ++at) {
        if (!boundary(doc, at)) continue;
        if (!regex.Match(doc, at, doc.size(), RE2::ANCHOR_START, pieces.data(), pieces.size())) continue;
        for (const auto &piece : pieces) {
            if (!piece.data()) {
                matches[at].insert(matches[at].end(), {-1, -1});
            } else {
                const size_t a = piece.data() - doc.data(), b = a + piece.size();
                if (!boundary(doc, a) || !boundary(doc, b)) throw runtime_error("posición UTF-8");
                matches[at].push_back(a);
                matches[at].push_back(b);
            }
        }
    }
    Row starts, global;
    long long from = 0, previous = -1;
    for (size_t i = 0; i <= doc.size(); ++i) {
        if (!boundary(doc, i)) continue;
        size_t j = i;
        while (j < matches.size() && matches[j].empty()) ++j;
        if (j == matches.size()) {
            starts.insert(starts.end(), {-1, -1});
            continue;
        }
        const Row &row = matches[j];
        starts.insert(starts.end(), row.begin(), row.end());
        if (static_cast<long long>(i) < from) continue;
        if (row[0] != row[1] || row[1] != previous) {
            global.insert(global.end(), row.begin(), row.end());
            previous = row[1];
        }
        // El siguiente inicio admisible se determina al recorrer las fronteras.
        from = row[1] + (row[0] == row[1]);
    }
    cout << '[' << (full ? "true" : "false") << ',' << groups << ',';
    show(starts);
    cout << ',';
    show(global);
    cout << "]\n";
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    string line;
    while (getline(cin, line)) {
        size_t i = line.find('\t'), j = line.find('\t', i+1);
        check(decode(line.substr(0, i)), decode(line.substr(i+1, j-i-1)));
    }
}
