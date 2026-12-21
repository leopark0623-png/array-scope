// A preloaded tile with a memory return path outside the mesh reset domain.
#include "model.hpp"
#include <iostream>
#include <sstream>
#include <tuple>

using namespace arrayscope;

static int number(int lo, int hi) {
    int v;
    if (!(std::cin >> v) || v<lo || v>hi)
        throw std::invalid_argument("missing or out-of-range integer");
    return v;
}

struct Job {
    int reset;
    std::vector<int> delays;
    Matrix a, b;
};

struct Packet {
    int issue, due, tag, slot;
    std::vector<Token> lanes;
};

static Matrix matrix(int rows, int cols) {
    Matrix m(rows,std::vector<int>(cols));
    for (auto& row : m)
        for (auto& v : row) v = number(-128,127);
    return m;
}

// A reply names a physical slot. Only the trace needs its full issue clock.
struct Slot {
    int sent = -1;
    std::vector<Token> data;
    bool filled() const { return !data.empty(); }
};

static std::vector<int> delays() {
    std::string raw;
    if (!(std::cin >> raw) || raw.size()>191 || raw.back()==',')
        throw std::invalid_argument("invalid delay pattern");
    std::istringstream parts(raw);
    std::vector<int> result;
    for (std::string item; std::getline(parts,item,',');) {
        if (result.size()==64 || item.empty() || item.size()>2 ||
            item.find_first_not_of("0123456789")!=std::string::npos ||
            std::stoi(item)<1 || std::stoi(item)>64)
            throw std::invalid_argument("expected 1 to 64 delays in 1..64");
        result.push_back(std::stoi(item));
    }
    return result;
}

int main(int argc, char** argv) try {
    const bool windowed=argc!=1;
    int width=1;
    std::string consume="1";
    if (windowed) {
        if (argc!=4 || std::string(argv[1])!="--window" ||
            std::string(argv[2]).size()!=1 || argv[2][0]<'1' || argv[2][0]>'4')
            throw std::invalid_argument("usage: late --window DEPTH MESH_READY");
        width=argv[2][0]-'0';
        consume=argv[3];
        if (consume.size()>64 || consume.find('1')==std::string::npos ||
            consume.find_first_not_of("01")!=std::string::npos)
            throw std::invalid_argument("invalid mesh-ready mask");
    }
    const int d=number(1,16), h=number(1,d), k=number(1,128), w=number(1,d);
    const int bits=number(0,2), n=number(1,64);
    std::string ready;
    if (!(std::cin >> ready) || ready.size()>64 || ready.find('1')==std::string::npos ||
        ready.find_first_not_of("01")!=std::string::npos)
        throw std::invalid_argument("expected 1 to 64 binary slots with a ready edge");
    std::vector<Job> jobs;
    for (int i=0;i<n;++i) {
        int reset = i ? number(jobs.back().reset+1,199999) : number(-1,-1);
        auto pattern=windowed ? delays() : std::vector<int>{number(1,64)};
        jobs.push_back({reset,pattern,matrix(h,k),matrix(k,w)});
    }
    std::cin >> std::ws;
    if (!std::cin.eof()) throw std::invalid_argument("extra input");

    Tile tile{};
    tile.h=h;
    tile.w=w;
    Mesh mesh(d);
    Matrix result(h,std::vector<int>(w));
    const int inputs=k+std::max(h,w)-1, length=k+h+w-2;
    const std::vector<Token> empty(2*d);
    std::vector<Packet> flight;
    int epoch=0, step=0, finish=-1, peak=0, waits=0, dropped=0;
    std::vector<Slot> ring(width);
    int next=0, occupied_peak=0, ready_peak=0, overtakes=0, blocked=0;
    std::ostringstream out;
    out << R"({"trace":[)";
    int t=0;
    for (;finish<0 || !flight.empty();++t) {
        if ((t+1)*d*d>200000) throw std::invalid_argument("PE capture limit exceeded");
        const bool reset=epoch+1<n && jobs[epoch+1].reset==t;
        if (reset) {
            ++epoch;
            step=0;
            next=0;
            std::fill(ring.begin(),ring.end(),Slot{});
            mesh.clear();
        }
        const int tag=epoch% (1<<bits);
        const auto& job=jobs[epoch];
        int issue=-1, offer=-1, offered_tag=-1;
        bool advance=false, guard=false;
        const char* action=reset ? "reset" : "idle";
        // Due time orders the queue. A later request cannot displace a
        // blocked head because latency is positive and the head is due.
        int retire=-1, offered_slot=-1;
        bool gap=false;
        if (!flight.empty() && flight.front().due<=t) {
            auto& p=flight.front();
            offer=p.issue;
            offered_tag=p.tag;
            offered_slot=p.slot;
            if (!reset) {
                if (ready[t%ready.size()]=='0') action="hold";
                else {
                    if (next>step && p.tag==tag) {
                        auto& slot=ring.at(p.slot);
                        if (slot.sent<0 || slot.filled()) throw std::logic_error("unreserved response");
                        slot.data=std::move(p.lanes);
                        if (p.slot!=step%width && !ring[step%width].filled()) ++overtakes;
                        action="take";
                    } else {
                        ++dropped;
                        action="drop";
                    }
                    flight.erase(flight.begin());
                }
            }
        }
        if (!reset && finish<0) {
            // A return can bypass to the mesh or wait in its reserved slot.
            // Only the oldest diagonal may advance. Tail bubbles also need enable.
            auto& head=ring[step%width];
            gap=step<inputs && !head.filled() &&
                std::any_of(ring.begin(),ring.end(),[](const Slot& x){return x.filled();});
            if (gap) ++blocked;
            if (consume[t%consume.size()]=='1' && (step>=inputs || head.filled())) {
                mesh.tick_pins(tile,step,step>=inputs ? empty : head.data);
                if (step<inputs) {
                    retire=head.sent;
                    head=Slot{};
                }
                advance=true;
                ++step;
            }
            if (step==length) {
                if (epoch+1<n) throw std::invalid_argument("reset scheduled after retirement");
                mesh.retire(tile,result,k);
                finish=t;
            } else if (next<inputs && next-step<width) {
                // Before the first issue all same-tag packets are obsolete.
                // Later issues can only see this generation under that tag.
                guard=next==0 && std::any_of(flight.begin(),flight.end(),
                                  [tag](const Packet& p){return p.tag==tag;});
                if (guard) ++waits;
                else {
                    const int slot=next%width;
                    if (ring[slot].sent!=-1) throw std::logic_error("slot still owned");
                    ring[slot].sent=t;
                    Packet packet{t,t+job.delays[next%job.delays.size()],tag,slot,empty};
                    for (int i=0;i<d;++i) {
                        const int q=next-i;
                        if (q<0 || q>=k) continue;
                        if (i<h) packet.lanes[i]={q,job.a[i][q]};
                        if (i<w) packet.lanes[d+i]={q,job.b[q][i]};
                    }
                    issue=next++;
                    flight.push_back(std::move(packet));
                    std::sort(flight.begin(),flight.end(),[](const Packet& a,const Packet& b){
                        return std::tie(a.due,a.issue)<std::tie(b.due,b.issue);
                    });
                }
            }
        }
        peak=std::max(peak,int(flight.size()));
        if (t) out << ',';
        out << R"({"epoch":)" << epoch << R"(,"issue":)" << issue
            << R"(,"offer":)" << offer << R"(,"tag":)" << offered_tag
            << R"(,"action":")" << action << R"(","advance":)" << advance
            << R"(,"guard":)" << guard << R"(,"live":)" << flight.size();
        if (windowed) {
            const int count=std::count_if(ring.begin(),ring.end(),[](const Slot& x){return x.filled();});
            ready_peak=std::max(ready_peak,count);
            occupied_peak=std::max(occupied_peak,count+int(flight.size()));
            out << R"(,"retire":)" << retire << R"(,"slot":)" << offered_slot
                << R"(,"gap":)" << gap << R"(,"ring":[)";
            for (int i=0;i<width;++i) {
                if (i) out << ',';
                out << '[' << ring[i].sent << ',' << ring[i].filled() << ']';
            }
            out << ']';
        }
        out << R"(,"cells":[)";
        bool sep=false;
        for (const auto& pe:mesh.cells()) {
            if (sep) out << ',';
            sep=true;
            out << '[' << (pe.east.q>=0) << ',' << pe.east.value << ','
                << (pe.south.q>=0) << ',' << pe.south.value << ',' << pe.sum << ']';
        }
        out << "]}";
    }
    out << R"(],"finish":)" << finish << R"(,"quiet":)" << t-1
        << R"(,"peak":)" << peak << R"(,"waits":)" << waits
        << R"(,"dropped":)" << dropped;
    if (windowed)
        out << R"(,"depth":)" << width << R"(,"resident_peak":)" << occupied_peak
            << R"(,"buffered_peak":)" << ready_peak << R"(,"overtakes":)" << overtakes
            << R"(,"gap_clocks":)" << blocked;
    out << R"(,"c":[)";
    for (int i=0;i<h;++i) {
        if (i) out << ',';
        out << '[';
        for (int j=0;j<w;++j) out << (j?",":"") << result[i][j];
        out << ']';
    }
    std::cout << out.str() << "]}\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
