// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, in a file of its own for the test on the PC (test/notif_host.c).
// Reading the notifications on the screen: command 0x7C brings one page each, made by the PC like those above, into the
// 8 KB at the top of the RAM (tested at the start, rest_ok). On the notifications page Fn+Enter (nav 3) starts, the page keys
// and the knob (1, 2) go through them, Fn+Enter or Fn+Esc (3, 4) or a minute without a key ends it.
//   00                        which set is here: its sum, 0 = none
//   00 slot image             page `slot`, in order from 0; answer: the sum so far; slot 0 starts a new set
//   00 FF count new sum(4)    the set is complete if the sum is right; `new` pages (signed) are new in front of the old ones, so that
//                             who is reading stays at the same notification
#define NT_MAX 18u // Python: screentheme.NOTIF_PAGES
static uint8_t  nt_count, nt_next, nt_at, nt_was; // pages here, pages of a set on its way, page being read (from 1), the one before a new set
static uint8_t  rest_ok;                          // the RAM that was tested last: 1 good, 2 good and in use
static uint32_t nt_id, nt_sum, nt_until;          // nt_until: end of reading, or (nt_was) of waiting for the rest of a set

TH_CODE static void nt_pick(void) { // before a page is drawn: the page of the one being read, or the overview
    th_pc_img[0] = nt_at ? (const uint8_t *)NT_RAM + (nt_at - 1u) * PC_PAGE_MAX : pc_page_id[0] ? (const uint8_t *)PC_PAGE_RAM : 0;
}

TH_CODE static void nt_drop(void) {
    nt_count = nt_next = nt_at = nt_was = 0;
    nt_id = nt_sum = 0;
}

TH_CODE static int nt_nav(uint8_t dir) { // -> 1: the key was for us
    if (!nt_count || up.active || !power_on || !builtin_shown(2) || dir < 1u || dir > 4u) {
        return 0;
    }
    if (!nt_at) {
        if (dir != 3u) {
            return 0;
        }
        nt_at = 1;
    } else if (dir == 2u) { // the knob clockwise, "down" as in the menu: the next one
        nt_at = nt_at < nt_count ? (uint8_t)(nt_at + 1u) : 1u;
    } else if (dir == 1u) {
        nt_at = nt_at > 1u ? (uint8_t)(nt_at - 1u) : nt_count;
    } else {
        nt_at = 0;
    }
    nt_until    = ms_now + 60000u;
    page_change = 1;
    return 1;
}

// Navigation 5 (Fn+Backspace held): home, the status page, at once, from any page and from reading. -> 1: it was this key. Nothing is drawn when home is
// showing already, and a running upload keeps the screen.
TH_CODE static int nav_home(uint8_t dir) {
    if (dir != 5u) {
        return 0;
    }
    if (!up.active && (page || nt_at || nt_was)) {
        nt_at = nt_was = 0;
        page           = 0;
        page_change    = 1;
    }
    return 1;
}

TH_CODE static int nt_task(void) { // -> 1: a new set is on its way to somebody reading, leave the picture as it is
    if ((nt_at || nt_was) && (int32_t)(ms_now - nt_until) >= 0) {
        nt_at = nt_was = 0;
        page_change    = 1;
    }
    return nt_was;
}

TH_CODE static void nt_command(const uint8_t *p, uint32_t n) {
    uint8_t status = 0;
    up_cmd         = 0;
    if (!rest_ok) {
        status = 1;
    } else if (n == 8u && p[1] == 0xFFu) {
        uint32_t want = (uint32_t)p[4] << 24 | (uint32_t)p[5] << 16 | (uint32_t)p[6] << 8 | p[7];
        if (!p[2]) { // none
            page_change |= nt_at | nt_was;
            nt_drop();
        } else if (p[2] != nt_next || want != nt_sum) {
            status = 4;
        } else {
            nt_count = nt_next;
            nt_id    = nt_sum;
            if (nt_was) {
                int32_t at  = (int32_t)nt_was + (int8_t)p[3];
                nt_at       = at < 1 ? 1u : at > nt_count ? nt_count : (uint8_t)at;
                nt_was      = 0;
                nt_until    = ms_now + 60000u;
                page_change = 1;
            }
        }
    } else if (n > 2u) {
        uint32_t slot = p[1];
        uint8_t *d    = (uint8_t *)NT_RAM + slot * PC_PAGE_MAX;
        n -= 2u;
        if (slot == 0) {
            uint8_t was = nt_at ? nt_at : nt_was;
            nt_drop();
            nt_pick();
            nt_was   = was;
            nt_until = ms_now + 3000u;
            rest_ok  = 2;
        }
        if (slot != nt_next || slot >= NT_MAX || n > PC_PAGE_MAX) {
            status = 2;
        } else {
            for (uint32_t i = 0; i < n; i++) {
                d[i]   = p[i + 2u];
                nt_sum = (nt_sum << 1 | nt_sum >> 31) + d[i];
            }
            if (n >= THEME_HEADER && th_valid(d, n)) {
                nt_next++;
            } else {
                status = 4;
            }
        }
        send_reply(0x7C, status, nt_sum);
        return;
    }
    send_reply(0x7C, status, nt_id);
}
