// Clock-enable replay of installation records into a registered 32-bit sink.
#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using Word = std::uint32_t;
struct Record {
    int edge;
    std::array<Word,4> fields;
};

static int number(std::istringstream& in, int lo, int hi) {
    int n;
    if (!(in >> n) || n < lo || n > hi) throw std::invalid_argument("bad number");
    return n;
}

static void replay(const std::string& line) {
    std::istringstream in(line);
    const int cycles = number(in,1,65536);
    const int depth = number(in,1,64);
    std::string format, policy, ready;
    in >> format >> policy >> ready;
    if ((format!="raw" && format!="packed") || (policy!="hold" && policy!="drop") ||
        ready.size()>256 || ready.find('1')==std::string::npos ||
        ready.find_first_not_of("01")!=std::string::npos)
        throw std::invalid_argument("bad configuration");
    const int count = number(in,0,1024);
    std::vector<Record> input(count);
    int last = -1;
    for (auto& r:input) {
        last = r.edge = number(in,last+1,cycles-1);
        auto& f = r.fields;
        f[0] = number(in,1,16);
        f[1] = number(in,1,4096);
        f[2] = number(in,1,16);
        f[3] = number(in,1,128);
        if (f[3]>f[1]) throw std::invalid_argument("depth exceeds K");
    }
    std::string extra;
    if (in >> extra) throw std::invalid_argument("trailing input");

    const int width = format=="packed" ? 1 : 4;
    std::vector<Word> ring(depth*width);
    int head=0, tail=0, used=0, beat=0, peak=0;
    int wall=0, logical=0, index=0, finish=0;
    std::ostringstream words, decisions;
    while (logical<cycles || used) {
        // The old head owns this edge. An empty queue cannot bypass.
        if (used && ready[wall%ready.size()]=='1') {
            words << '[' << wall << ',' << ring[head*width+beat] << "],";
            if (++beat==width) {
                beat=0;
                head=(head+1)%depth;
                --used;
            }
        }
        bool enable=true;
        if (index<count && input[index].edge==logical) {
            if (used==depth && policy=="hold") {
                enable=false;
            } else {
                decisions << '[' << wall << ',' << (used<depth) << "],";
                const auto& f=input[index++].fields;
                if (used<depth) {
                    if (width==1) {
                        ring[tail]=f[0] | (f[1]<<5) | (f[2]<<18) | (f[3]<<23);
                    } else {
                        for (int k=0;k<4;++k) ring[tail*width+k]=f[k];
                    }
                    tail=(tail+1)%depth;
                    ++used;
                    if (used>peak) peak=used;
                }
            }
        }
        if (enable && logical<cycles && ++logical==cycles) finish=wall+1;
        ++wall;
    }
    auto array=[](const std::ostringstream& out) {
        auto s=out.str();
        if (!s.empty()) s.pop_back();
        return "["+s+"]";
    };
    std::cout << "{\"producer\":" << finish << ",\"total\":" << wall
              << ",\"peak\":" << peak << ",\"decisions\":" << array(decisions)
              << ",\"words\":" << array(words) << "}\n";
}

int main() try {
    std::string line;
    while (std::getline(std::cin,line)) replay(line);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
