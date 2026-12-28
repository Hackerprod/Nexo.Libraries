// El oráculo solo pregunta al motor. Dos predicados distinguen U de F.
#include "media_integration.h"
#include "h5_parser_profile.h"
#include "media_v3_cases.h"
#include <clocale>

namespace media_test {
using Arena = media_condition_allocation_scope_s;

void observe(const Catalog& c, size_t index, NodePtr ptr, Arena& arena) {
    auto* inverse = media_condition_not(ptr, &arena);
    for (size_t e = 0; e < c.env.size(); ++e) {
        bool hit = media_condition_matches(ptr, &c.env[e]);
        bool negated = media_condition_matches(inverse, &c.env[e]);
        require(!(hit && negated), "predicados incompatibles");
        std::cout << c.id << " M " << index << ' ' << e << ' ' << (hit ? 'T' : negated ? 'F' : 'U')
                  << ' ' << hit << ' ' << negated << '\n';
    }
}

void v3(const Catalog& c, size_t i, const Text& s, NodePtr node, const Diagnostics& messages) {
    static const auto small = media_v3::cases(320, 600);
    static const auto large = media_v3::cases(800, 600);
    const auto& rows = c.id.starts_with("m-v3-320-") ? small : large;
    auto index = bounded(c.id.substr(9), 0, 165)*32 + i;
    if (index >= rows.size()) return; // Las once extensiones del original.
    const auto& expected = rows.at(index);
    int lengths = 0;
    for (auto& d : messages) lengths += d.code == "AUIMED003";
    require(s == expected.query && media_condition_matches(node, &c.env.front()) == expected.matches &&
            (expected.syntax ? (!messages.empty() && !lengths) :
             (int(messages.size()) == lengths && lengths == expected.unknown)), "matriz V3");
}

void check_bits() {
    Arena arena;
    const std::pair<const char*, uint64_t> samples[] = {
        {"1e-320x", 2024}, {"-1e-324x", 1ULL << 63}, {"1.7976931348623157e308dpcm", 0x7ff0000000000000ULL},
        {"0e-999x", 0}, {"1e-999x", 0}, {"-1e-999x", 1ULL << 63},
        {"2.2250738585072012e-308x", 1ULL << 52}, {"2.2250738585072013e-308x", 1ULL << 52},
        {"5e-324x", 1}, {"4940656458412465441765687928682213723650598026143247644255856825006755072702087518652998363616359923797965646954457177309266567103559397963987747960107818781263007131903114045278458171678489821036887186360569987307230500063874091535649843873124733972731696151400317153853980741262385655911710266585566867681870395603106249319452715914924553293054565444011274801297099995419319894090804165633245247571478690147267801593552386115501348035264934720193790268107107491703332226844753335720832431936092382893458368060106011506169809753078342277318329247904982524730776375927247874656084778203734469699533647017972677717585125660551199131504891101451037862738167250955837389733598993664809941164205702637090279242767544565229087538682506419718265533447265625e-1074x", 1}};
    for (const auto& [word, pattern] : samples) {
        auto text = Text("(resolution:") + word + ")";
        auto* node = media_condition_parse(text.c_str(), nullptr, nullptr, 0, &arena);
        require(node->kind == media_condition_s::kind_t::resolution_feature &&
                bits(node->resolution_dppx) == pattern, "umbral de resolución");
    }
}

void run(const Catalog& c) {
    Arena arena;
    std::vector<NodePtr> nodes;
    const auto& id = c.id;
    std::cout << id << " S " << c.env.size() << ' ' << c.queries.size() << ' ' << c.links.size() << ' ' << c.mode << '\n';
    for (size_t i = 0; i < c.queries.size(); ++i) {
        Text s = expand(c.queries.at(i));
        Diagnostics messages;
        auto* node = media_condition_parse(s.c_str(), capture, &messages, 0, &arena);
        auto profile = media_condition_profile(std::string_view(s));
        nodes.push_back(node);
        if (id.starts_with("m-v3-")) v3(c, i, s, node, messages);
        if (id == "m-control") {
            auto* other = media_condition_parse(s.c_str(), nullptr, nullptr, 123, &arena);
            auto* a = media_condition_not(node, &arena);
            auto* b = media_condition_not(other, &arena);
            for (auto& env : c.env)
                require(media_condition_matches(node, &env) == media_condition_matches(other, &env) &&
                        media_condition_matches(a, &env) == media_condition_matches(b, &env), "offset y callback");
        }
        std::cout << id << " Q " << i << ' ' << std::strlen(s.c_str()) << ' ' << profile.full_consumption
                  << ' ' << profile.profile_supported << ' ' << profile.saw_unknown_or_discarded
                  << ' ' << profile.consumed_bytes << ' ' << messages.size() << '\n';
        for (size_t j = 0; j < messages.size(); ++j) {
            const auto& d = messages[j];
            std::cout << id << " D " << i << ' ' << j << ' ' << d.code << ' ' << encode(d.property)
                      << ' ' << encode(d.value) << ' ' << encode(d.message) << '\n';
        }
        observe(c, i, node, arena);
    }
    for (auto& op : c.links) {
        auto* ptr = op.left == -1 ? nullptr : nodes.at(op.left);
        for (int i = 0; i < op.count; ++i) {
            if (op.op == "and") ptr = media_condition_and(ptr, nodes.at(op.right), &arena);
            if (op.op == "or") ptr = media_condition_or(ptr, nodes.at(op.right), &arena);
            if (op.op == "not") ptr = media_condition_not(ptr, &arena);
            if (op.op == "share") ptr = media_condition_or(ptr, ptr, &arena);
        }
        std::cout << id << " L " << nodes.size() << ' ' << op.op << ' '
                  << (op.left == -1 ? "-" : std::to_string(op.left)) << ' '
                  << (op.right == -1 ? "-" : std::to_string(op.right)) << ' ' << op.count << '\n';
        observe(c, nodes.size(), ptr, arena);
        nodes.push_back(ptr);
    }
    if (c.mode == "F") fixture(c, nodes);
    if (c.mode.starts_with("P")) inheritance(c, nodes.front());
    if (c.mode == "V") no_substitution(c, nodes);
}
}

int main() {
    using namespace media_test;
    Text line;
    try {
        require(std::setlocale(LC_ALL, "C") != nullptr, "locale C");
        check_sheets();
        check_bits();
        std::set<Text> seen;
        while (std::getline(std::cin, line)) {
            require(!std::cin.eof(), "falta LF");
            run(read(line, seen));
        }
        require(!seen.empty() && std::cin.eof() && !std::cin.bad() && std::cout.good(), "sección vacía o E/S");
    } catch (const std::exception& ex) {
        std::cerr << "Medios: " << ex.what() << " [" << line.substr(0, 60) << "]\n";
        return 2;
    }
}
