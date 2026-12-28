// Comparadores de desarrollo. Se preparan los patrones y los datos fuera
// del intervalo de ejecución. La interfaz de lotes se comparte con Nexo.
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
#include <re2/re2.h>

#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

using namespace std;
using Clock = chrono::steady_clock;
using I = int64_t;
using Table = unordered_map<string, string>;
using Data = unique_ptr<pcre2_match_data, decltype(&pcre2_match_data_free)>;

static I elapsed(Clock::time_point start) {
    return chrono::duration_cast<chrono::nanoseconds>(Clock::now() - start).count();
}

static string load(const string &path) {
    if (path == "-") return {};
    ifstream file(path, ios::binary);
    if (!file) throw runtime_error("no se pudo leer " + path);
    return {istreambuf_iterator<char>(file), {}};
}

static void write_file(const string &path, const string &data) {
    if (!ofstream(path, ios::binary).write(data.data(), data.size()))
        throw runtime_error("fallo al escribir " + path);
}

static Table load_map(const string &path) {
    Table table;
    if (path == "-") return table;
    ifstream file(path);
    string row;
    while (getline(file, row)) {
        size_t sep = row.find('\t');
        table.emplace(row.substr(0, sep), row.substr(sep + 1));
    }
    return table;
}

struct Span { I start = -1, end = -1; };
struct Sums {
    I a = 0, b = 0, c = 0;
    void add(Span s) { a += s.start; b += s.end; ++c; }
};

enum class Engine { RE2, PCRE, JIT };

static Engine engine(const string &name) {
    if (name == "re2") return Engine::RE2;
    if (name == "pcre2") return Engine::PCRE;
    if (name == "pcre2-jit") return Engine::JIT;
    throw runtime_error("motor desconocido");
}

static void info() {
    uint32_t jit = 0, depth = 0, heap = 0, limit = 0;
    PCRE2_UCHAR version[128] = {};
    pcre2_config(PCRE2_CONFIG_JIT, &jit);
    pcre2_config(PCRE2_CONFIG_DEPTHLIMIT, &depth);
    pcre2_config(PCRE2_CONFIG_HEAPLIMIT, &heap);
    pcre2_config(PCRE2_CONFIG_MATCHLIMIT, &limit);
    pcre2_config(PCRE2_CONFIG_VERSION, version);
    cout << "{\"pcre2\":\"" << version << "\",\"jit\":" << jit
         << ",\"match_limit\":" << limit << ",\"depth_limit\":" << depth
         << ",\"heap_limit_kib\":" << heap << ",\"re2_max_mem_bytes\":"
         << RE2::Options().max_mem() << "}\n";
}

static PCRE2_SPTR bytes(const string &s) {
    return reinterpret_cast<PCRE2_SPTR>(s.data());
}

struct Program {
    Engine kind;
    unique_ptr<RE2> re;
    unique_ptr<pcre2_code, decltype(&pcre2_code_free)> pc{nullptr, pcre2_code_free};
    int groups = 0;

    Program(Engine kind, const string &pattern) : kind(kind) {
        if (kind == Engine::RE2) {
            re = make_unique<RE2>(pattern);
            if (!re->ok()) throw runtime_error(re->error());
            groups = re->NumberOfCapturingGroups();
            return;
        }
        int error = 0;
        PCRE2_SIZE pos = 0;
        pc.reset(pcre2_compile(bytes(pattern), pattern.size(),
                               PCRE2_UTF | PCRE2_DOLLAR_ENDONLY, &error, &pos, nullptr));
        if (!pc) throw runtime_error("pcre2_compile " + to_string(error));
        uint32_t n = 0;
        pcre2_pattern_info(pc.get(), PCRE2_INFO_CAPTURECOUNT, &n);
        groups = n;
        if (kind == Engine::JIT) {
            int rc = pcre2_jit_compile(pc.get(), PCRE2_JIT_COMPLETE);
            PCRE2_SIZE size = 0;
            pcre2_pattern_info(pc.get(), PCRE2_INFO_JITSIZE, &size);
            if (rc != 0 || !size) throw runtime_error("JIT no disponible " + to_string(rc));
        }
    }

    // El banco solo genera patrones de anchura positiva en recorridos globales.
    bool find(const string &s, size_t from, Span *spans, int count, pcre2_match_data *data) const {
        if (kind == Engine::RE2) {
            re2::StringPiece pieces[3];
            if (!re->Match(s, from, s.size(), RE2::UNANCHORED, pieces, count)) return false;
            for (int i = 0; i < count; ++i) {
                if (!pieces[i].data()) { spans[i] = {}; continue; }
                auto start = pieces[i].data() - s.data();
                spans[i] = {start, start + I(pieces[i].size())};
            }
            return true;
        }
        int rc = kind == Engine::JIT
            ? pcre2_jit_match(pc.get(), bytes(s), s.size(), from, PCRE2_NO_UTF_CHECK, data, nullptr)
            : pcre2_match(pc.get(), bytes(s), s.size(), from,
                          PCRE2_NO_UTF_CHECK | PCRE2_NO_JIT, data, nullptr);
        if (rc == PCRE2_ERROR_NOMATCH) return false;
        if (rc < 0) throw runtime_error("pcre2_match " + to_string(rc));
        auto *pairs = pcre2_get_ovector_pointer(data);
        for (int i = 0; i < count; ++i)
            spans[i] = {I(pairs[2*i]), I(pairs[2*i+1])};
        return true;
    }

    // Patrón \A sobre el sujeto entero a partir de cero, con validación
    // UTF-8 del propio PCRE2 y sin JIT. El coste se mide en filas separadas.
    bool valid(const string &s, pcre2_match_data *data) const {
        return pcre2_match(pc.get(), bytes(s), s.size(), 0, PCRE2_NO_JIT, data, nullptr) >= 0;
    }
};

static void validate(Engine kind, const string &s, pcre2_match_data *data) {
    if (kind != Engine::RE2 && !Program(Engine::PCRE, "\\A").valid(s, data))
        throw runtime_error("texto UTF-8 inválido");
}

enum class Op { Compile, Exists, Find, Count, Ranges, List, Captures, Literal,
                Format, Constant, Map, Validate };

static Op operation(const string &name) {
    static const unordered_map<string, Op> names = {
        {"compile", Op::Compile}, {"exists", Op::Exists}, {"find", Op::Find},
        {"count", Op::Count}, {"ranges", Op::Ranges}, {"list", Op::List},
        {"captures", Op::Captures}, {"literal", Op::Literal}, {"format", Op::Format},
        {"constant", Op::Constant}, {"map", Op::Map}, {"validate", Op::Validate}};
    return names.at(name);
}

static void walk(const Program &p, const string &s, Op op, Sums &sums, pcre2_match_data *data) {
    Span hit[3];
    const int count = op == Op::Captures ? p.groups + 1 : 1;
    size_t at = 0;
    vector<Span> list;
    while (p.find(s, at, hit, count, data)) {
        if (op == Op::Count) ++sums.a;
        else if (op == Op::List) list.push_back(hit[0]);
        else for (int i = 0; i < count; ++i)
            if (hit[i].start >= 0) sums.add(hit[i]);
        at = hit[0].end;
    }
    for (auto span : list) sums.add(span);
}

// Todos los valores y claves del corpus son ASCII. La única separación
// alrededor de las claves de la plantilla es el espacio ordinario.
static string render(const Program &p, const string &s, const Table &table,
                     Op op, pcre2_match_data *data) {
    Span hit[3];
    const int count = op == Op::Literal ? 1 : p.groups + 1;
    string out;
    size_t at = 0;
    while (p.find(s, at, hit, count, data)) {
        out.append(s, at, hit[0].start - at);
        if (op == Op::Format) {
            out.append(s, hit[2].start, hit[2].end - hit[2].start);
            out.push_back(':');
            out.append(s, hit[1].start, hit[1].end - hit[1].start);
        } else if (op == Op::Map) {
            auto a = hit[1].start, b = hit[1].end;
            while (a < b && s[a] == ' ') ++a;
            while (a < b && s[b-1] == ' ') --b;
            auto it = table.find(s.substr(a, b-a));
            if (it != table.end()) out += it->second;
        } else out += "$1";
        at = hit[0].end;
    }
    out.append(s, at);
    return out;
}

static void batches(Engine kind, Op op, const string &pattern, const string &doc,
                    const string &expected, const Table &table) {
    Data data(pcre2_match_data_create(3, nullptr), pcre2_match_data_free);
    validate(kind, doc, data.get());
    auto p = make_unique<Program>(kind, pattern);
    if (p->groups > 2) throw runtime_error("más grupos de los previstos");
    cout << "READY" << endl;
    I n;
    while (cin >> n && n) {
        Sums sums;
        Span first;
        string result;
        const auto start = Clock::now();
        for (I i = 0; i < n; ++i) {
            switch (op) {
            case Op::Compile:
                p = make_unique<Program>(kind, pattern);
                sums.a += p->groups + 1;
                break;
            case Op::Exists:
                sums.a += p->find(doc, 0, nullptr, 0, data.get());
                break;
            case Op::Find:
                if (!p->find(doc, 0, &first, 1, data.get())) first = {};
                sums.a += first.start;
                sums.b += first.end;
                break;
            case Op::Count: case Op::Ranges: case Op::List: case Op::Captures:
                walk(*p, doc, op, sums, data.get());
                break;
            case Op::Validate:
                sums.a += p->valid(doc, data.get());
                break;
            default:
                result = render(*p, doc, table, op, data.get());
                sums.a += result.size();
                break;
            }
        }
        I ns = elapsed(start);
        if (op == Op::Compile) {
            if (!p->find(doc, 0, &first, 1, data.get())) first = {};
            sums.b = first.start;
            sums.c = first.end;
        }
        if (result != expected) throw runtime_error("la sustitución difiere");
        cout << ns << ' ' << sums.a << ' ' << sums.b << ' ' << sums.c << endl;
    }
}

static uint32_t djb2(const string &value) {
    uint32_t h = 5381;
    for (unsigned char b : value) h = 33 * h + b;
    return h;
}

// Casos completos de LangArena 644f217. Ver LICENSE-LangArena.
static void arena(Engine kind, string mode, string which, const string &base) {
    const bool logs = which == "log";
    const bool large = mode == "run";
    int warm = large ? (logs ? 2 : 10) : 1, runs = large ? (logs ? 10 : 50) : 2;
    string dir = "bench/.work/" + mode + "/";
    const string suffix = logs ? ".log" : ".tpl";
    auto s = load(dir + "original" + suffix);
    Table table = logs ? Table{} : load_map(dir + "table.tsv");
    Data data(pcre2_match_data_create(3, nullptr), pcre2_match_data_free);
    validate(kind, s, data.get());
    ifstream patterns("bench/patterns.tsv");
    vector<Program> programs;
    string row;
    for (int i = 0; getline(patterns, row); ++i)
        if (logs == (i < 13)) programs.emplace_back(kind, row.substr(0, row.find('\t')));
    if (programs.size() != (logs ? 13 : 1)) throw runtime_error("patrones incompletos");
    vector<I> values;
    values.reserve((warm + runs) * programs.size());
    Clock::time_point start;
    uint32_t checksum = 0;
    string result;
    for (int i = 0; i < warm + runs; ++i) {
        if (i == warm) start = Clock::now();
        if (logs) {
            for (auto &p : programs) {
                Sums sums;
                walk(p, s, Op::Count, sums, data.get());
                values.push_back(sums.a);
                checksum += sums.a;
            }
        } else {
            result = render(programs[0], s, table, Op::Map, data.get());
            values.push_back(result.size());
            checksum += result.size();
        }
    }
    I ns = elapsed(start);
    if (!logs) checksum += djb2(result);
    cout << ns << ' ' << checksum << ' ' << s.size();
    if (!logs) {
        Sums sums;
        walk(programs[0], s, Op::Count, sums, data.get());
        cout << ' ' << djb2(result) << ' ' << sums.a;
    }
    cout << " [";
    for (size_t i = 0; i < values.size(); ++i) cout << (i ? "," : "") << values[i];
    cout << "]\n";
    write_file(base + suffix, s);
    if (!logs) write_file(base + ".out", result);
}

int main(int argc, char **argv) {
    try {
        if (argc == 2 && string(argv[1]) == "info") { info(); return 0; }
        if (argc == 6 && string(argv[2]) == "arena") {
            arena(engine(argv[1]), argv[3], argv[4], argv[5]);
        } else if (argc == 8) {
            batches(engine(argv[1]), operation(argv[2]), argv[3], load(argv[4]),
                    load(argv[5]), load_map(argv[6]));
        } else return 2;
    } catch (const exception &e) {
        cerr << e.what() << endl;
        return 1;
    }
}
