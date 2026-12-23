#include "../src/stream.hpp"
#include <iostream>
#include <sstream>

using namespace arrayscope;

// Return, collect and issue events precede the clock delimiter.
// A negative classification is represented by the event name, never
// by an oracle issue number. Preserve every lane, even on a stalled edge.
struct Writer final : WireObserver {
    void reply(const Reply& r, bool ready, bool dropped) override {
        std::cout<<(dropped ? (ready ? "drop" : "old") : (ready ? "take" : "hold"))
                 <<' '<<r.tag<<' '<<r.slot<<' '<<r.sequence;
        for (auto [lane,value]:r.lanes) std::cout<<' '<<lane<<' '<<value;
        std::cout<<'\n';
    }
    void collect(int tag,int slot,int seq) override {
        std::cout<<"collect "<<tag<<' '<<slot<<' '<<seq<<'\n';
    }
    void issue(int tag,int slot,int seq) override {
        std::cout<<"issue "<<tag<<' '<<slot<<' '<<seq<<'\n';
    }
    void tick(int clock,bool reset,bool tail) override {
        std::cout<<(reset ? "reset" : tail ? "tail" : "tick")<<' '<<clock<<'\n';
    }
};

static Problem job(int g) {
    return {1,4,1,{{-128+g,-91+g,-54+g,-17+g}},{{127-g},{108-g},{89-g},{70-g}}};
}

static void require(bool ok) {
    if (!ok) throw std::invalid_argument("bad capture input or replay mismatch");
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        std::string line;
        while (std::getline(std::cin,line)) {
            Config c;
            c.size=c.copy_width=1;
            c.banks=c.bandwidth=4;
            c.response="elastic";
            c.return_path="tagged";
            c.order="snake";
            c.credits=2;
            c.resume=c.replace=c.recycle=c.split_words=c.wire=true;
            std::istringstream in(line);
            int delay,second;
            require(bool(in>>c.tags>>delay>>c.response_ready>>c.reset_at>>second));
            in>>std::ws;
            std::string policy="cyclic", pattern="single";
            if (!in.eof()) {
                require(bool(in>>policy>>pattern));
                in>>std::ws;
            }
            require(policy=="cyclic" || policy=="whole" || policy=="pool");
            require(pattern=="single" || pattern=="double");
            const auto mode=policy=="pool" ? Allocation::pool :
                            policy=="whole" ? Allocation::whole : Allocation::cyclic;
            require(in.eof() && c.tags>=1 && c.tags<=4 && delay>=2 && delay<=64 &&
                    c.response_ready.size()<=64 && c.response_ready.find('1')!=std::string::npos &&
                    c.response_ready.find_first_not_of("01")==std::string::npos &&
                    c.reset_at>=0 && second>c.reset_at && second<=63);
            c.resets={c.reset_at,second};
            // The simulator repeats its latency vector. Span the entire
            // run so that even a 64-clock READY gap cannot repeat the
            // two slow requests. At most 12 reads, each waiting up to
            // 64 clocks for flight and 64 for service if serialized.
            c.latency.assign(2048,1);
            c.latency[3]=delay;
            c.latency[4]=delay-1;
            if (pattern=="double") {
                c.latency[8]=delay;
                c.latency[9]=delay-1;
            }
            const auto first=job(0);
            const std::vector<Problem> retries{job(1),job(2)};
            const auto plan=schedule(first,c);
            Writer writer;
            Stream watched(first,c,plan,mode), bare(first,c,plan,mode);
            watched.observe_wire(writer);
            const auto out=watched.series(retries);
            require(out==bare.series(retries) && watched.stats().cycles==bare.stats().cycles);
            std::cout<<"end "<<watched.stats().cycles<<' '<<out.at(0).at(0)<<'\n';
        }
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<'\n';
        return 2;
    }
}
