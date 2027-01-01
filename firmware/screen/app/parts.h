// SPDX-License-Identifier: GPL-3.0-or-later
// Live parts over a film (format OZP1, docs/screen-parts.md): pictures that come and go with the time, Caps Lock, a notification, the link or the weather,
// each with a movement of its own. Part of film.h; pc-app/openzoom_app/parts.py does the same for the preview and writes the format.
//
//   0  "OZP1", size, u16 parts, u16 curves, u32 where the parts are, u32 where the curves are, u16 how long the longest event takes in ms,
//      u16 flags (1: 12-hour clock, 2: some lie on the ground), 24: for each trigger u16 how long its events take, 0
//   a part, 20 bytes: trigger, flags, u16 for which of its values it is there, first strip, end strip, middle strip, ms a strip (PF_SPREAD),
//      u16 delay in ms when it comes, and when it goes, curve when it comes, and when it goes, u16 the line it leans around, u32 its lines
//   its lines: for every panel line of its strips an offset, and one more for the end; there runs as in FM_OVER, with kind 3: colours, two in a word
//   a curve, 8 bytes: u32 its samples, u16 how many, u16 ms from one to the next. A sample: i16 height in 1/8 pixel, i8 lean in 1/1024, u8 level (0 to 8)
//
// A part with PF_FRAMES is a sequence of pictures, its curves are not used: ms a strip is ms a picture, the low byte of the line it leans around how many
// pictures show it coming (the last one stays), the high byte how many show it going. Its lines: the offsets of all pictures, one after the other.
//
// What a part looks like depends only on the time since its trigger changed, so nothing is remembered but those times (in the PSRAM: PA_ST). Parts with
// PF_BAKED lie on the ground itself: they are mixed into a copy of the film's picture (FM_BAKED) and cost nothing while nothing changes; such a page has a
// film that stands still.
#pragma once
#define PA_MAGIC 0x31505A4FUL // "OZP1"
#define PA_MAX 96u
#define PA_SHOWN 72u // at the same time
#define PA_FULL 8u
#define PA_TAGS 10u
enum { PT_H1, PT_H2, PT_M1, PT_M2, PT_CAPS, PT_COUNT, PT_NEWS, PT_LINK, PT_BATTERY, PT_SKY }; // triggers; their values: pa_value
enum { PF_SPREAD = 1, PF_BAKED = 2, PF_ONCE = 4, PF_FRAMES = 8 }; // ONCE: the first curve is all of it
struct pa_state {
    uint32_t at, until;       // the time it was last worked out for; when all is at rest
    uint32_t since[PA_TAGS];
    uint8_t  was[PA_TAGS], is[PA_TAGS];
    uint8_t  first, count;    // first: nothing is known yet
    uint8_t  lines, line[FM_STRIPS]; // strips of the ground that wait to be mixed anew, the oldest first
};
struct pa_now {
    int32_t  dy; // in 1/8 pixel
    int32_t  lean;
    uint32_t level;
    uint32_t frame;
};
struct pa_show { // the parts to be drawn, for the strips
    struct { int16_t dy; int8_t lean; uint8_t level, i, s0, s1, frame; } p[PA_SHOWN];
    const uint8_t *b;
    uint32_t       n;
};

PA_CODE static int pa_ok(const uint8_t *b, uint32_t size) { // everything but the runs, which are looked at while they are drawn
    if (size < 48u || th_u32(b) != PA_MAGIC || th_u32(b + 4) > size || th_u32(b + 4) < 48u) {
        return 0;
    }
    uint32_t all = th_u32(b + 4), n = th_u16(b + 8), nc = th_u16(b + 10), at = th_u32(b + 12), cu = th_u32(b + 16);
    if (n > PA_MAX || !nc || nc > 64u || ((at | cu | all) & 3u) || at > all || (all - at) / 20u < n || cu > all || (all - cu) / 8u < nc) {
        return 0;
    }
    for (uint32_t i = 0; i < nc; i++) {
        const uint8_t *c = b + cu + 8u * i;
        uint32_t       o = th_u32(c), k = th_u16(c + 4);
        if (!k || !th_u16(c + 6) || (o & 3u) || o > all || (all - o) / 4u < k) {
            return 0;
        }
    }
    for (uint32_t i = 0; i < n; i++) {
        const uint8_t *p = b + at + 20u * i;
        uint32_t       d = th_u32(p + 16), many = p[1] & PF_FRAMES ? (uint32_t)p[14] + p[15] : 1u, lines = 4u * ((uint32_t)p[5] - p[4]) * many + 1u, was = 0;
        if ((p[1] & PF_FRAMES) && ((p[1] & (PF_SPREAD | PF_BAKED)) || !p[7] || !p[14] || many > 255u)) {
            return 0;
        }
        if (p[0] >= PA_TAGS || p[5] > FM_STRIPS || p[4] >= p[5] || p[6] < p[4] || p[6] >= p[5] || p[12] >= nc || p[13] >= nc || (d & 3u) || d > all || (all - d) / 4u < lines) {
            return 0;
        }
        for (uint32_t l = 0; l < lines; l++) {
            uint32_t o = th_u32(b + d + 4u * l);
            if (o < was || (o & 3u) || o > all) {
                return 0;
            }
            was = o;
        }
    }
    return 1;
}

PA_CODE static const uint8_t *pa_of(uint8_t page) { // the parts of a page, or 0
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        if (w[0] == TW_PARTS) {
            return th_img + th_u32(w + 4);
        }
    }
    return 0;
}

PA_CODE static uint8_t pa_value(const struct th_state *s, uint32_t trigger, int half) { // 0 to 15; 15: not known
    if (trigger <= PT_M2) {
        if (s->sod < 0) {
            return 15u;
        }
        uint32_t m = (uint32_t)s->sod / 60u, h = m / 60u % 24u;
        m %= 60u;
        if (half) {
            h = (h + 11u) % 12u + 1u;
            if (trigger == PT_H1 && h < 10u) {
                return 14u; // no figure
            }
        }
        return (uint8_t)(trigger == PT_H1 ? h / 10u : trigger == PT_H2 ? h % 10u : trigger == PT_M1 ? m / 10u : m % 10u);
    }
    switch (trigger) {
        case PT_CAPS:
            return s->leds >> 1 & 1u;
        case PT_COUNT:
            return (s->valid >> 30 & 1u) && s->val[30] > 0;
        case PT_LINK:
            return s->conn < 15u ? s->conn : 15u;
        case PT_BATTERY: // 0 enough or not known, 1 low, 2 charging (charge 1: only on USB power)
            return s->charge == 2u ? 2u : !s->charge && s->battery && s->battery <= 15u;
        case PT_SKY:
            return (s->valid >> 29 & 1u) && s->val[29] > 0 && s->val[29] < 15 ? (uint8_t)s->val[29] : 0u;
        default:
            return 0;
    }
}

// Part p at time t (ms), strip s: where it is and how much of it is there.
PA_CODE static struct pa_now pa_at(const uint8_t *b, const uint8_t *p, const struct pa_state *st, uint32_t t, uint32_t s) {
    struct pa_now r = {0, 0, 0, 0};
    uint32_t      tag = p[0], mask = th_u16(p + 2), old = mask >> st->was[tag] & 1u, now = mask >> st->is[tag] & 1u;
    if (p[1] & PF_ONCE) {
        old = 0;
        now = 1;
    }
    int32_t d = (int32_t)(t - st->since[tag]) - (int32_t)th_u16(p + (now ? 8 : 10));
    if (p[1] & PF_FRAMES) {
        r.frame = p[14] - 1u; // at rest
        if (old != now && d > -60000) {
            uint32_t k = d < 0 ? 0u : (uint32_t)d / p[7];
            if (d < 0) {
                now = old;
            } else if (k < p[now ? 14 : 15]) {
                r.frame = now ? k : p[14] + k;
                now     = 1;
            } else if (p[1] & PF_ONCE) {
                now = 0;
            }
        } else if (p[1] & PF_ONCE) {
            now = 0;
        }
        r.level = now ? PA_FULL : 0u;
        return r;
    }
    if (old != now && d > -60000) {
        const uint8_t *c = b + th_u32(b + 16) + 8u * p[now ? 12 : 13];
        uint32_t       n = th_u16(c + 4), ms = th_u16(c + 6), k;
        if (p[1] & PF_SPREAD) {
            uint32_t a = p[4], z = p[5] - 1u, mid = p[6], far = mid - a > z - mid ? mid - a : z - mid, off = s > mid ? s - mid : mid - s;
            d -= (int32_t)((now ? off : far > off ? far - off : 0u) * p[7]);
        }
        if (d < 0) {
            now = old;
        } else if ((k = (uint32_t)d / ms) < n) {
            const uint8_t *q = b + th_u32(c) + 4u * k, *e = k + 1u < n ? q + 4 : q;
            int32_t        f = (int32_t)((uint32_t)d % ms), a = (int16_t)th_u16(q), z = (int16_t)th_u16(e);
            r.dy    = a + (z - a) * f / (int32_t)ms;
            r.lean  = (int8_t)q[2] + ((int8_t)e[2] - (int8_t)q[2]) * f / (int32_t)ms;
            r.level = q[3] < PA_FULL ? q[3] : PA_FULL;
            return r;
        } else if (p[1] & PF_ONCE) {
            now = 0;
        }
    } else if (p[1] & PF_ONCE) {
        now = 0;
    }
    r.level = now ? PA_FULL : 0u;
    return r;
}

FM_FAST static void fm_over(const volatile uint32_t *q, const volatile uint32_t *end, uint16_t *row);
TH_CODE static void fm_all(void);

// A line of runs that is moved by dy pixels or only partly there, over a line of the screen.
PA_CODE static void pa_line(const uint32_t *q, const uint32_t *end, uint16_t *row, int32_t dy, uint32_t level) {
    while (q < end && *q) {
        uint32_t h = *q++, n = h >> 8 & 255u, kind = h >> 16, words = kind == 1u ? 1u : kind == 2u ? n : (n + 1u) / 2u;
        int32_t  y = (int32_t)(h & 255u) + dy;
        if (words > (uint32_t)(end - q)) {
            return;
        }
        uint32_t i = y < 0 ? (uint32_t)-y : 0u, e = y + (int32_t)n > (int32_t)FM_ROW ? (y < (int32_t)FM_ROW ? (uint32_t)((int32_t)FM_ROW - y) : 0u) : n;
        if (level == PA_FULL && kind != 2u) { // most of a figure that falls
            FM_SPENT(1, e > i ? e - i : 0u);
            const uint16_t *c = (const uint16_t *)(const void *)q + (kind == 1u ? 0u : i), step = kind != 1u;
            for (uint16_t *o = row + y + (int32_t)i, *z = row + y + (int32_t)e; o < z; c += step) {
                *o++ = *c;
            }
            q += words;
            continue;
        }
        FM_SPENT(2, e > i ? e - i : 0u);
        for (; i < e; i++) {
            uint16_t *o = row + y + (int32_t)i;
            if (kind != 2u) {
                uint32_t c = kind == 1u ? *q : q[i / 2u] >> (i & 1u) * 16u & 0xFFFFu;
                *o         = (uint16_t)(level < PA_FULL ? fm_mix(*o, c, 2u * level) : c);
                continue;
            }
            uint32_t v = q[i], u = *o;
            u  = (((u | u << 16) & FM_MASK) * (v & 31u) + (v & ~31u)) >> 5 & FM_MASK;
            u  = (u | u >> 16) & 0xFFFFu;
            *o = (uint16_t)(level < PA_FULL ? fm_mix(*o, u, 2u * level) : u);
        }
        q += words;
    }
}

PA_CODE static void pa_draw(const uint8_t *b, const uint8_t *p, const struct pa_now *m, uint32_t s, uint32_t *strip) { // what of a part lies in strip s
    const uint8_t *lines = b + th_u32(p + 16) + 16u * (s - p[4] + m->frame * ((uint32_t)p[5] - p[4]));
    for (uint32_t l = 0; l < 4u; l++) {
        const uint32_t *q = (const uint32_t *)(const void *)(b + th_u32(lines + 4u * l)), *e = (const uint32_t *)(const void *)(b + th_u32(lines + 4u * l + 4u));
        uint16_t       *row = (uint16_t *)(void *)strip + l * FM_ROW;
        if (q == e) {
            continue;
        }
        if (!m->dy && !m->lean && m->level == PA_FULL) {
            fm_over(q, e, row);
        } else {
            int32_t dy = m->dy * 128 + ((int32_t)th_u16(p + 14) - (int32_t)(4u * s + l)) * m->lean;
            pa_line(q, e, row, (dy + 512) >> 10, m->level);
        }
    }
}

PA_CODE static int pa_baked(const uint8_t *b) {
    return b && (th_u16(b + 22) & 2u);
}

// The parts of the page that lie loose over the ground, as pa_step has left them. -> which picture the ground is
PA_CODE static uint32_t pa_gather(uint8_t page, struct pa_show *v) {
    struct pa_state st;
    const uint8_t  *b = pa_of(page);
    fm_bytes(&st, PA_ST, sizeof st);
    v->b = b;
    v->n = 0;
    for (uint32_t i = 0; b && i < th_u16(b + 8) && v->n < PA_SHOWN; i++) {
        const uint8_t *p = b + th_u32(b + 12) + 20u * i;
        if (p[1] & PF_BAKED) {
            continue;
        }
        struct pa_now m = pa_at(b, p, &st, st.at, p[6]);
        if (m.level) {
            v->p[v->n].dy    = (int16_t)m.dy;
            v->p[v->n].lean  = (int8_t)m.lean;
            v->p[v->n].level = (uint8_t)m.level;
            v->p[v->n].i     = (uint8_t)i;
            v->p[v->n].frame = (uint8_t)m.frame;
            v->p[v->n].s0    = p[4];
            v->p[v->n++].s1  = p[5];
        }
    }
    return pa_baked(b) ? FM_BAKED : FM_FILM;
}

PA_CODE static void pa_lay(const struct pa_show *v, uint32_t s, uint32_t *strip) {
    for (uint32_t i = 0; i < v->n; i++) {
        if (s >= v->p[i].s0 && s < v->p[i].s1) {
            struct pa_now m;
            m.dy    = v->p[i].dy;
            m.lean  = v->p[i].lean;
            m.level = v->p[i].level;
            m.frame = v->p[i].frame;
            pa_draw(v->b, v->b + th_u32(v->b + 12) + 20u * v->p[i].i, &m, s, strip);
        }
    }
}

PA_CODE static void pa_bake(const uint8_t *b, const struct pa_state *st, uint32_t t, uint32_t s) { // strip s of the ground
    uint32_t *o = fmr.strip[0];
    FM_SPENT(3, 2);
    fm_copy(o, FM_PIC(FM_FILM) + s * 4u * FM_ROW, FM_STRIP_WORDS);
    for (uint32_t i = 0; i < th_u16(b + 8); i++) {
        const uint8_t *p = b + th_u32(b + 12) + 20u * i;
        if ((p[1] & PF_BAKED) && s >= p[4] && s < p[5]) {
            struct pa_now m = pa_at(b, p, st, t, s);
            if (m.level) {
                pa_draw(b, p, &m, s, o);
            }
        }
    }
    fm_copy((uint32_t *)(uintptr_t)(FM_PIC(FM_BAKED) + s * 4u * FM_ROW), (const volatile uint16_t *)o, FM_STRIP_WORDS);
}

// How many strips of the ground may be mixed anew in one step: light is heavy work, and a figure that falls must not wait for it. What does not fit
// waits in line, the oldest first, so that light still spreads the way it was made to.
PA_CODE static uint32_t pa_may(void) {
    uint32_t busy = 0; // strips that are drawn anyway
    for (uint32_t k = 0; k < FM_STRIPS; k++) {
        busy += fm.need[k >> 3] >> (k & 7u) & 1u;
    }
    return busy > 24u ? 2u : busy > 12u ? 3u : 4u;
}

// What has changed since the last call: marks its strips. s->ms is the time. all = 1: everything, at rest where nothing just happened.
PA_CODE static void pa_step(const struct th_state *s, uint8_t page, int all) {
    const uint8_t *b = pa_of(page);
    if (!b) {
        return;
    }
    struct pa_state st; // on the stack: the PSRAM is slow
    fm_bytes(&st, PA_ST, sizeof st);
    uint32_t        t = s->ms, was = st.at, half = th_u16(b + 22) & 1u, bake = pa_baked(b);
    uint8_t         again[FM_BITS];
    for (uint32_t i = 0; i < FM_BITS; i++) {
        again[i] = 0;
    }
    uint32_t broken = 0; // triggers whose last change was not over yet
    if (st.first) {
        for (uint32_t i = 0; i < PA_TAGS; i++) {
            st.was[i] = st.is[i] = pa_value(s, i, (int)half);
            st.since[i] = t - 100000u;
        }
        st.count = (s->valid >> 30 & 1u) ? (uint8_t)s->val[30] : 0u;
        st.until = t;
        st.first = 0;
        st.lines = 0;
        all      = 1;
    }
    for (uint32_t i = 0; i < PA_TAGS; i++) {
        uint8_t v = pa_value(s, i, (int)half);
        if (i == PT_NEWS) {
            uint8_t c = (s->valid >> 30 & 1u) ? (uint8_t)s->val[30] : 0u;
            uint8_t more = c > st.count;
            st.count     = c;
            if (!more) {
                continue;
            }
        } else if (v == st.is[i]) {
            continue;
        }
        if ((int32_t)(was - st.since[i]) < (int32_t)th_u16(b + 24 + 2u * i)) {
            broken |= 1u << i;
        }
        st.was[i]   = st.is[i];
        st.is[i]    = v;
        st.since[i] = t;
        st.until    = t + th_u16(b + 20);
    }
    if (all) {
        st.lines = 0;
        fm_all();
        for (uint32_t k = 0; k < FM_STRIPS && bake; k++) {
            pa_bake(b, &st, t, k);
            FM_POLL();
        }
    } else if ((int32_t)(st.until - was) > 0) {
        for (uint32_t i = 0; i < th_u16(b + 8); i++) {
            const uint8_t *p = b + th_u32(b + 12) + 20u * i;
            if ((int32_t)(st.since[p[0]] + th_u16(b + 24 + 2u * p[0]) - was) <= 0) {
                continue; // at rest
            }
            uint32_t tag = p[0], sees = (1u << st.was[tag]) | (1u << st.is[tag]), mask = th_u16(p + 2);
            if (broken >> tag & 1u) { // it goes on from where it would have ended
                for (uint32_t k = p[4]; k < p[5]; k++) {
                    (p[1] & PF_BAKED ? again : fm.need)[k >> 3] |= (uint8_t)(1u << (k & 7u));
                }
                continue;
            }
            if (!(p[1] & PF_ONCE) && (!(mask & sees) || (mask & sees) == sees)) {
                continue; // there or not there, before and after
            }
            for (uint32_t k = p[4]; k < p[5]; k++) {
                struct pa_now a = pa_at(b, p, &st, was, k), z = pa_at(b, p, &st, t, k);
                if (a.level != z.level || (a.frame != z.frame && z.level) || ((a.dy != z.dy || a.lean != z.lean) && z.level)) {
                    if (!(p[1] & PF_SPREAD)) {
                        k = p[4];
                    }
                    for (; k < p[5]; k++) {
                        (p[1] & PF_BAKED ? again : fm.need)[k >> 3] |= (uint8_t)(1u << (k & 7u));
                        if (p[1] & PF_SPREAD) {
                            break;
                        }
                    }
                } else if (!(p[1] & PF_SPREAD)) {
                    break;
                }
            }
        }
        for (uint32_t i = 0; i < st.lines; i++) {
            again[st.line[i] >> 3] &= (uint8_t)~(1u << (st.line[i] & 7u)); // already waits
        }
        for (uint32_t k = 0; k < FM_STRIPS; k++) {
            if (again[k >> 3] >> (k & 7u) & 1u) {
                st.line[st.lines++] = (uint8_t)k;
            }
        }
    }
    if (st.lines) {
        uint32_t n = pa_may();
        n          = n < st.lines ? n : st.lines;
        for (uint32_t i = 0; i < n; i++) {
            pa_bake(b, &st, t, st.line[i]);
            fm.need[st.line[i] >> 3] |= (uint8_t)(1u << (st.line[i] & 7u));
        }
        st.lines -= (uint8_t)n;
        for (uint32_t i = 0; i < st.lines; i++) {
            st.line[i] = st.line[i + n];
        }
    }
    st.at = t;
    fm_bytes(PA_ST, &st, sizeof st);
}
