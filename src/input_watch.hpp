#pragma once
#include "model.hpp"
#include <ostream>

namespace arrayscope {
// Consume mesh boundary samples only on advances. Keep the two source
// matrices independent of panel loads, cache promotion and packet storage.
class InputWatch {
    Problem first{}, next{};
    int d=0, reset=-1, epoch=0, tile=0, diagonal=0;
    int edges=0, tokens=0, wrong_values=0, wrong_sources=0, bad=0;
    // One entry per physical input. -1 means empty, -(t+2) is a grant
    // awaiting acceptance, and nonnegative t is ready for consumption.
    std::vector<std::int32_t> origins;
    int expected_issue=-1, wrong_lanes=0;
    bool labels=false;
    struct Witness {
        int clock=-1, epoch=0, tile=0, step=0, lane=0, q=0, value=0;
        Token seen;
    } witness;

public:
    void begin(const Config& c, const Problem& job, const Problem* replacement) {
        d=c.size;
        reset=c.reset_at;
        labels=c.check_inputs==3;
        if (c.check_inputs>=2) origins.assign(2*d,-1);
        first=job;
        next=replacement ? *replacement : job;
    }

    // Repeated launches retry the same replacement before any lane advances.
    // The operand set stays fixed, but source clocks must follow the last reset.
    void restart_launch(int clock) {
        if (edges || epoch) throw std::logic_error("late launch restart");
        reset=clock;
        cancel();
    }

    void cancel() {
        std::fill(origins.begin(),origins.end(),-1);
    }

    void grant(int clock, int lane) {
        auto& slot=origins.at(lane);
        if (slot!=-1) throw std::logic_error("duplicate lane grant");
        slot=-(clock+2);
    }

    void accept(int clock, int issued, int lane) {
        auto& slot=origins.at(lane);
        if (issued<0 || issued>=clock || slot!=-(issued+2))
            throw std::logic_error("response does not match lane grant");
        slot=issued;
    }

    void sample(int clock, const std::vector<Token>& pins) {
        if (!epoch && clock>reset) {
            epoch=1;
            tile=diagonal=0;
        }
        const auto& p=epoch ? next : first;
        int columns=(p.n+d-1)/d;
        int row=tile/columns, col=tile%columns;
        if (row%2) col=columns-1-col;
        int i=row*d, j=col*d;
        if (i>=p.m || int(pins.size())!=2*d)
            throw std::logic_error("unexpected input frame");
        int h=std::min(d,p.m-i), w=std::min(d,p.n-j);
        ++edges;
        for (int lane=0;lane<2*d;++lane) {
            int pos=lane%d, q=diagonal-pos;
            bool left=lane<d;
            bool valid=pos<(left?h:w) && q>=0 && q<p.k;
            int value=valid ? (left?p.a[i+pos][q]:p.b[q][j+pos]) : 0;
            const auto& x=pins[lane];
            tokens+=valid;
            bool data=x.q!=(valid?q:-1) || (valid && x.value!=value);
            bool source=valid ? x.issued<=(epoch?reset:-1) || x.issued>=clock : x.issued!=-1;
            int origin=-1;
            if (!origins.empty()) {
                origin=origins[lane];
                if (valid ? origin<0 : origin!=-1)
                    throw std::logic_error("advance without matching deliveries");
                source=source || x.issued!=origin;
                origins[lane]=-1;
            }
            wrong_values+=data;
            wrong_sources+=source;
            bool routed=labels && x.original_lane!=(valid?lane:-1);
            wrong_lanes+=routed;
            if (data || source || routed) {
                if (++bad==1) {
                    expected_issue=origin;
                    witness={clock,epoch,tile,diagonal,lane,valid?q:-1,value,x};
                }
            }
        }
        if (++diagonal==p.k+h+w-2) {
            ++tile;
            diagonal=0;
        }
    }

    void report(std::ostream& o, int cycles) const {
        const auto& p=epoch ? next : first;
        if (epoch!=(cycles>reset) || diagonal || tile!=((p.m+d-1)/d)*((p.n+d-1)/d))
            throw std::logic_error("incomplete input sweep");
        if (std::any_of(origins.begin(),origins.end(),[](int x){ return x!=-1; }))
            throw std::logic_error("unfinished lane grants");
        o << R"(,"input_watch":{"advances":)" << edges << R"(,"tokens":)" << tokens
          << R"(,"data_errors":)" << wrong_values << R"(,"source_errors":)" << wrong_sources
          << R"(,"bad_lanes":)" << bad << R"(,"first":)";
        const auto& f=witness;
        if (!bad) o << "null";
        else {
            o << R"({"cycle":)" << f.clock << R"(,"generation":)" << f.epoch
               << R"(,"tile":)" << f.tile << R"(,"step":)" << f.step
               << R"(,"lane":)" << f.lane << R"(,"expected":[)" << f.q << ',' << f.value
               << R"(],"observed":[)" << f.seen.q << ',' << f.seen.value
               << R"(],"issued":)" << f.seen.issued;
            if (!origins.empty()) o << R"(,"expected_issue":)" << expected_issue;
            if (labels) o << R"(,"source_lane":)" << f.seen.original_lane;
            o << '}';
        }
        if (!origins.empty()) o << R"(,"issue_slots":)" << origins.size();
        if (labels) o << R"(,"lane_errors":)" << wrong_lanes;
        o << '}';
    }
};
}
