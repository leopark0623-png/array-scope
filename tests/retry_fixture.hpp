#pragma once
#include "../src/stream.hpp"

namespace arrayscope {
inline Config retry_fixture() {
    Config c;
    c.trace = c.resume = c.replace = c.panel_resets = c.response_reset = c.trace_retirement = true;
    c.reset_at = 0;
    c.start_mask = 3;
    c.decision_delay = 2;
    c.lookup_gaps[0] = 1;
    c.read_bypass = c.register_read = true;
    c.order = "snake";
    c.response = "elastic";
    c.return_path = "tagged";
    c.bandwidth = c.banks = 4;
    c.size = c.cache = c.copy_width = 2;
    c.check_inputs = 3;
    c.sum_guard = 13;
    c.read_ready = "10";
    c.write_ready = "001";
    c.commit_ready = "01";
    return c;
}

} // namespace arrayscope
