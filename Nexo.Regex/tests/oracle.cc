// Referencias de desarrollo. Un proceso por motor, con el documento original
// en cada consulta y avance global según la definición de la biblioteca.
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
#include <re2/re2.h>

#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;
using Row = vector<int64_t>;

static string decode(const string &hex) {
    auto digit = [](char c) { return c <= '9' ? c - '0' : c - 'a' + 10; };
    string out;
    for (size_t i = 0; i < hex.size(); i += 2)
        out += char(digit(hex[i]) * 16 + digit(hex.at(i + 1)));
    return out;
}

// No consultar el motor en un byte de continuación, aunque la expresión
// pueda devolver un vacío ahí. Se mantiene el contexto del texto original.
static bool boundary(const string &text, size_t at) {
    return at <= text.size() && (at == text.size() || (text[at] & 192) != 128);
}

static size_t next_scalar(const string &text, size_t at) {
    do { ++at; } while (at < text.size() && !boundary(text, at));
    return at;
}

template <class Matcher>
void collect(const string &text, int n, Matcher match, const bool *fallback = nullptr) {
    Row row(2 * (n + 1), -1);
    const bool full = match(0, true, row);
    Row all;
    int64_t prev = -1;
    int64_t at = 0;
    while (at <= int64_t(text.size()) && match(at, false, row)) {
        for (int64_t offset : row)
            if (offset != -1 && !boundary(text, size_t(offset)))
                throw runtime_error("Captura fuera de una frontera UTF-8");
        at = row[1];
        if (row[0] != at || at != prev) {
            all.insert(all.end(), row.begin(), row.end());
            prev = at;
        }
        if (row[0] == at) {
            if (at == int64_t(text.size())) break;
            at = next_scalar(text, at);
        }
    }
    cout << '[' << (all.empty() ? "false" : "true") << ','
         << (full ? "true" : "false") << ',' << n << ",[";
    for (size_t i = 0; i < all.size(); ++i)
        cout << (i ? "," : "") << all[i];
    cout << (fallback && *fallback ? "],\"PCRE2_ERROR_MATCHLIMIT→DFA\"]\n" : "]]\n");
}

static void re2_case(const string &pattern, const string &text) {
    RE2::Options opt;
    opt.set_log_errors(false);
    RE2 re(pattern, opt);
    if (!re.ok()) { cout << "null\n"; return; }
    int n = re.NumberOfCapturingGroups();
    vector<re2::StringPiece> pieces(n + 1);
    collect(text, n, [&](size_t at, bool full, Row &row) {
        const auto anchor = full ? RE2::ANCHOR_BOTH : RE2::ANCHOR_START;
        while (!re.Match(text, at, text.size(), anchor, pieces.data(), pieces.size())) {
            if (full || at == text.size()) return false;
            at = next_scalar(text, at);
        }
        for (int i = 0; i <= n; ++i) {
            const auto &piece = pieces[i];
            row[i*2] = piece.data() ? piece.data() - text.data() : -1;
            row[i*2+1] = piece.data() ? row[i*2] + piece.size() : -1;
        }
        return true;
    });
}

static void pcre_case(const string &pattern, const string &text) {
    int error;
    PCRE2_SIZE where;
    auto re = pcre2_compile(reinterpret_cast<PCRE2_SPTR>(pattern.data()), pattern.size(),
                            PCRE2_UTF | PCRE2_DOLLAR_ENDONLY | PCRE2_ALT_CIRCUMFLEX,
                            &error, &where, nullptr);
    if (!re) { cout << "null\n"; return; }
    uint32_t n;
    pcre2_pattern_info(re, PCRE2_INFO_CAPTURECOUNT, &n);
    auto data = pcre2_match_data_create_from_pattern(re, nullptr);
    bool fallback = false;
    collect(text, n, [&](size_t at, bool full, Row &row) {
        const auto flags = full ? PCRE2_ANCHORED | PCRE2_ENDANCHORED : 0;
        int rc = pcre2_match(re, reinterpret_cast<PCRE2_SPTR>(text.data()), text.size(),
                             at, flags, data, nullptr);
        if (rc == PCRE2_ERROR_MATCHLIMIT) {
            // Conservar el límite y consultar el DFA de PCRE2 para resolver
            // existencia o coincidencia completa. No inventar sus capturas.
            fallback = true;
            int stack[4096];
            rc = pcre2_dfa_match(re, reinterpret_cast<PCRE2_SPTR>(text.data()), text.size(),
                                 at, full ? PCRE2_ANCHORED : 0, data, nullptr, stack, 4096);
            if (rc == PCRE2_ERROR_NOMATCH) return false;
            if (rc >= 0 && full) return pcre2_get_ovector_pointer(data)[1] == text.size();
            throw runtime_error("El DFA no sustituye la extracción de capturas");
        }
        if (rc == PCRE2_ERROR_NOMATCH) return false;
        if (rc < 0) throw runtime_error("pcre2_match " + to_string(rc) + ": " + pattern);
        auto slots = pcre2_get_ovector_pointer(data);
        for (size_t i = 0; i < row.size(); ++i)
            row[i] = slots[i] == PCRE2_UNSET ? -1 : int64_t(slots[i]);
        return true;
    }, &fallback);
    pcre2_match_data_free(data);
    pcre2_code_free(re);
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc != 2 || (string(argv[1]) != "re2" && string(argv[1]) != "pcre2")) return 2;
    string line;
    while (getline(cin, line)) {
        const auto i = line.find('\t');
        const auto j = line.find('\t', i + 1);
        auto p = decode(line.substr(0, i));
        auto s = decode(line.substr(i + 1, j - i - 1));
        if (string(argv[1]) == "re2") re2_case(p, s);
        else pcre_case(p, s);
    }
}
