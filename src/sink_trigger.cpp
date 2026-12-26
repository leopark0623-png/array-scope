// Compare the complete sink bus on each clock, even during backpressure.
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

struct Row {
    int edge, reset, predicted, observed;
};

std::ostream& operator<<(std::ostream& out, const Row& r) {
    return out << '[' << r.edge << ',' << r.reset << ',' << r.predicted
               << ',' << r.observed << ']';
}

class Trigger {
    std::vector<Row> ring;
    std::size_t next = 0, used = 0;
    std::optional<Row> anchor;
    int first = -1, parity = -1;

public:
    explicit Trigger(int depth) : ring(depth) {}

    void accept(const Row& row) {
        const int diff = row.predicted ^ row.observed;
        // Compare all five control wires plus one data parity bit separately.
        int odd = 0;
        for (int x = diff & 255; x; x &= x - 1) odd ^= 1;
        if (parity < 0 && (odd || diff > 255)) parity = row.edge;
        if (first >= 0) return;

        if (row.reset) anchor = row;
        ring[next] = row;
        next = (next + 1) % ring.size();
        if (used < ring.size()) ++used;
        if (diff) first = row.edge;
    }

    void report(std::ostream& out) const {
        out << "{\"first\":" << first << ",\"parity\":" << parity << ",\"anchor\":";
        if (anchor && first >= 0) out << *anchor;
        else out << "null";
        out << ",\"window\":[";
        if (first >= 0) {
            for (std::size_t i = 0; i < used; ++i) {
                if (i) out << ',';
                out << ring[(next + ring.size() - used + i) % ring.size()];
            }
        }
        out << "]}\n";
    }
};

// Limit line storage even if the sender never supplies a newline.
template<class... Fields>
bool read_line(Fields&... values) {
    std::string line;
    char c;
    while (std::cin.get(c) && c != '\n') {
        if (line.size() == 127 || (c != ' ' && c != '\t' && c != '\r' &&
                                  (c < '0' || c > '9'))) return false;
        line += c;
    }
    std::istringstream input(line);
    char extra;
    return (input >> ... >> values) && !(input >> extra);
}

int main() {
    int length, depth;
    if (!read_line(length, depth) || length < 1 || length > 100000 ||
        depth < 1 || depth > 64) return 2;
    Trigger trigger(depth);
    for (int t = 0; t < length; ++t) {
        Row r;
        if (!read_line(r.edge, r.reset, r.predicted, r.observed) ||
            r.edge != t || (r.reset != 0 && r.reset != 1) ||
            r.predicted < 0 || r.predicted > 8191 ||
            r.observed < 0 || r.observed > 8191) return 2;
        trigger.accept(r);
    }
    if (std::cin.peek() != std::char_traits<char>::eof() || std::cin.bad()) return 2;
    trigger.report(std::cout);
}
