#pragma once
#include "pause_revision.hpp"
#include <utility>

namespace arrayscope {

// Rows for the first reading, columns for job 18. -1 denotes a missing observation.
// A nonempty encoder maps first-reading bins to a single decision bit.
struct HistoryPolicy {
    using Key = std::pair<int,int>;
    std::map<int,int> encoder;
    std::map<Key,PauseRevision::Plan> entries;

    int first_job=6;

    void validate() const {
        if (first_job<3 || first_job>=18) throw std::invalid_argument("invalid first job");
        if (!entries.count({-1,-1})) throw std::invalid_argument("missing default");
        for (auto [bin,bit] : encoder)
            if (bin<0 || bin>4095 || (bit!=0 && bit!=1))
                throw std::invalid_argument("invalid encoding");
        for (auto &[key,p] : entries) {
            auto [a,b]=key;
            if (a < -1 || a > (encoder.empty()?4095:1) || b < -1 || b>4095 ||
                !(18<p[0] && p[0]<p[1] && p[1]<p[2] && p[2]<=63))
                throw std::invalid_argument("invalid history entry");
        }
    }
};

// The caller keeps a validated, immutable table alive for the batch.
class PauseHistory {
    const HistoryPolicy &table;
    int done=2, early=-1;
    PauseRevision::Plan plan{};
public:
    explicit PauseHistory(const HistoryPolicy &policy) : table(policy) {
        table.validate();
    }
    PauseHistory(HistoryPolicy &&)=delete;

    // Call once after each completion starting with job 3. Failure consumes no job.
    int commit(int report=-1) {
        int j=done+1;
        if (j>64) throw std::logic_error("batch complete");
        if (report!=-1 && ((j!=table.first_job && j!=18) || report<1 || report>65535))
            throw std::invalid_argument("invalid report");
        int bin=report==-1 ? -1 : report/16;
        if (j==table.first_job) {
            early=bin;
            if (!table.encoder.empty()) {
                auto it=table.encoder.find(bin);
                early=it==table.encoder.end() ? -1 : it->second;
            }
        }
        if (j==18) {
            using Key=HistoryPolicy::Key;
            for (Key k : {Key{early,bin},Key{-1,bin},Key{early,-1},Key{-1,-1}}) {
                auto it=table.entries.find(k);
                if (it!=table.entries.end()) {
                    plan=it->second;
                    break;
                }
            }
        }
        done=j;
        return std::find(plan.begin(),plan.end(),j)==plan.end() ? 0 : 2;
    }
};
}
