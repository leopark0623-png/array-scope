#pragma once
#include <stdexcept>
#include <string>
#include <vector>

namespace arrayscope {

// Comma-separated leaves, e.g. 0C,10R,11C. Only the environment driver
// knows the phase. The controller receives one symbol per call.
class LaunchTree {
    struct Node {
        int child[3] = {-1,-1,-1};
        char action = 0;
    };
    std::vector<Node> nodes{Node{}};
    int current = 0;

    static int index(char bit) {
        if (bit=='0' || bit=='1') return bit-'0';
        if (bit=='x') return 2;
        throw std::invalid_argument("invalid launch observation");
    }
public:
    LaunchTree(const std::string& program, bool blind) {
        if (program.empty() || program.size()>64*66)
            throw std::invalid_argument("invalid launch table size");
        std::size_t start = 0;
        for (int count=0;; ++count) {
            auto end=program.find(',',start);
            auto leaf=program.substr(start,end-start);
            if (count>=64 || leaf.empty() || leaf.size()>65 ||
                (leaf.back()!='R' && leaf.back()!='C'))
                throw std::invalid_argument("invalid launch leaf");
            int n=0;
            for (std::size_t i=0;i+1<leaf.size();++i) {
                int b=index(leaf[i]);
                if ((b==2)!=blind || nodes[n].action)
                    throw std::invalid_argument("unobservable or shadowed launch prefix");
                int next=nodes[n].child[b];
                if (next<0) {
                    next=int(nodes.size());
                    nodes[n].child[b]=next;
                    nodes.emplace_back();
                }
                n=next;
            }
            for (int child : nodes[n].child)
                if (child>=0) throw std::invalid_argument("launch prefix shadows another leaf");
            if (nodes[n].action) throw std::invalid_argument("duplicate launch prefix");
            nodes[n].action=leaf.back();
            if (end==std::string::npos) break;
            start=end+1;
        }
    }

    char action() const { return nodes[current].action; }

    void observe(char bit) {
        int next=nodes[current].child[index(bit)];
        if (next<0) throw std::invalid_argument("no launch rule for observed history");
        current=next;
    }
};

}
